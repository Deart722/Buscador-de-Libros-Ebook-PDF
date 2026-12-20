"""Wikisource: textos de dominio público, exportables a EPUB."""
from __future__ import annotations

import asyncio
from urllib.parse import quote

import httpx

from ..models import Archivo, ErrorFuente, Resultado
from .base import pedir_json

EXPORTADOR = "https://ws-export.wmcloud.org/"


class Wikisource:
    nombre = "Wikisource"

    def __init__(self, idiomas: list[str]) -> None:
        self.idiomas = idiomas

    async def _buscar_idioma(self, idioma: str, consulta: str, cliente: httpx.AsyncClient, limite: int) -> list[Resultado]:
        datos = await pedir_json(
            cliente,
            f"https://{idioma}.wikisource.org/w/api.php",
            {"action": "query", "list": "search", "srsearch": consulta, "srlimit": limite, "format": "json"},
        )
        try:
            resultados = []
            for hallazgo in datos["query"]["search"]:
                titulo = hallazgo["title"]
                epub = str(httpx.URL(EXPORTADOR, params={"format": "epub", "lang": idioma, "page": titulo}))
                resultados.append(
                    Resultado(
                        titulo=titulo,
                        autores=[],
                        fuente=self.nombre,
                        pagina=f"https://{idioma}.wikisource.org/wiki/{quote(titulo.replace(' ', '_'), safe='/_')}",
                        archivos=[Archivo("epub", epub, self.nombre)],
                        idioma=idioma,
                    )
                )
            return resultados
        except (KeyError, TypeError) as error:
            raise ErrorFuente(f"Wikisource: respuesta inesperada ({error})") from error

    async def buscar(self, consulta: str, cliente: httpx.AsyncClient, limite: int) -> list[Resultado]:
        salidas = await asyncio.gather(
            *(self._buscar_idioma(i, consulta, cliente, limite) for i in self.idiomas),
            return_exceptions=True,
        )
        errores = [s for s in salidas if isinstance(s, BaseException)]
        if errores and len(errores) == len(salidas):
            raise errores[0] if isinstance(errores[0], ErrorFuente) else ErrorFuente(str(errores[0]))
        return [r for s in salidas if not isinstance(s, BaseException) for r in s][:limite]
