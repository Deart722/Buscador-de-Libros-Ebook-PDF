"""OAPEN y DOAB: libros académicos de acceso abierto (API REST de DSpace)."""
from __future__ import annotations

import httpx

from ..models import Archivo, ErrorFuente, Resultado
from .base import codigo_idioma, pedir_json

TIPOS = {"application/pdf": "pdf", "application/epub+zip": "epub"}


def _valores(item: dict) -> dict[str, list[str]]:
    por_clave: dict[str, list[str]] = {}
    for meta in item.get("metadata", []):
        por_clave.setdefault(meta["key"], []).append(meta["value"])
    return por_clave


class _DSpace:
    nombre: str
    base: str

    async def buscar(self, consulta: str, cliente: httpx.AsyncClient, limite: int) -> list[Resultado]:
        datos = await pedir_json(
            cliente,
            f"{self.base}/rest/search",
            {"query": consulta, "expand": "metadata,bitstreams", "limit": limite},
        )
        try:
            resultados = []
            for item in datos[:limite]:
                meta = _valores(item)
                archivos = [
                    Archivo(TIPOS[b["mimeType"]], self.base + b["retrieveLink"], self.nombre, b.get("sizeBytes"))
                    for b in item.get("bitstreams", [])
                    if b.get("mimeType") in TIPOS
                ]
                isbns = [
                    v.replace("-", "")
                    for clave in ("oapen.identifier.isbn", "dc.identifier.isbn")
                    for v in meta.get(clave, [])
                ]
                fecha = (meta.get("dc.date.issued") or [""])[0][:4]
                idioma = (meta.get("dc.language") or [None])[0]
                resultados.append(
                    Resultado(
                        titulo=(meta.get("dc.title") or [item["name"]])[0],
                        autores=meta.get("dc.contributor.author", []),
                        fuente=self.nombre,
                        pagina=f"{self.base}/handle/{item['handle']}",
                        archivos=archivos,
                        idioma=codigo_idioma(idioma),
                        anio=int(fecha) if fecha.isdigit() else None,
                        isbn=next((i for i in isbns if len(i) == 13), isbns[0] if isbns else None),
                    )
                )
            return resultados
        except (KeyError, TypeError, AttributeError) as error:
            raise ErrorFuente(f"{self.nombre}: respuesta inesperada ({error})") from error


class Oapen(_DSpace):
    nombre = "OAPEN"
    base = "https://library.oapen.org"


class Doab(_DSpace):
    nombre = "DOAB"
    base = "https://directory.doabooks.org"
