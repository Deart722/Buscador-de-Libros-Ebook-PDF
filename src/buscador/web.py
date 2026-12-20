"""Opción B: búsqueda web general de archivos EPUB y PDF con Brave Search (sin verificar)."""
from __future__ import annotations

import asyncio
from urllib.parse import urlparse

import httpx

from .fuentes.base import pedir_json
from .models import Archivo, ErrorFuente, Resultado

URL = "https://api.search.brave.com/res/v1/web/search"


class BuscadorWeb:
    nombre = "Web (sin verificar)"

    def __init__(self, clave: str, dominios_excluidos: list[str]) -> None:
        self.clave = clave
        self.dominios_excluidos = [d.lower() for d in dominios_excluidos]

    def _excluido(self, url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        return any(d in host for d in self.dominios_excluidos)

    async def _consulta(self, cliente: httpx.AsyncClient, consulta: str, formato: str, limite: int) -> list[dict]:
        datos = await pedir_json(
            cliente,
            URL,
            {"q": f"{consulta} filetype:{formato}", "count": min(limite, 20)},
            headers={"X-Subscription-Token": self.clave, "Accept": "application/json"},
        )
        try:
            return list(datos["web"]["results"])
        except (KeyError, TypeError) as error:
            raise ErrorFuente(f"Web: respuesta inesperada ({error})") from error

    async def buscar(self, consulta: str, cliente: httpx.AsyncClient, limite: int) -> list[Resultado]:
        epub, pdf = await asyncio.gather(
            self._consulta(cliente, consulta, "epub", limite),
            self._consulta(cliente, consulta, "pdf", limite),
        )
        vistos: set[str] = set()
        resultados: list[Resultado] = []
        for hallazgo in epub + pdf:
            try:
                url, titulo = hallazgo["url"], hallazgo["title"]
            except (KeyError, TypeError):
                continue
            if url in vistos or self._excluido(url):
                continue
            vistos.add(url)
            ruta = urlparse(url).path.lower()
            formato = "epub" if ruta.endswith(".epub") else "pdf" if ruta.endswith(".pdf") else None
            resultados.append(
                Resultado(
                    titulo=titulo,
                    autores=[],
                    fuente=self.nombre,
                    pagina=url,
                    archivos=[Archivo(formato, url, self.nombre)] if formato else [],
                    verificado=False,
                )
            )
        return resultados
