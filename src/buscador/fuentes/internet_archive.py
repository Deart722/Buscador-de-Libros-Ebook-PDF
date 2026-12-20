"""Internet Archive: solo ítems de descarga abierta (no los de préstamo)."""
from __future__ import annotations

import asyncio
from urllib.parse import quote

import httpx

from ..models import Archivo, ErrorFuente, Resultado
from .base import codigo_idioma, como_lista, pedir_json

BUSQUEDA = "https://archive.org/advancedsearch.php"
METADATOS = "https://archive.org/metadata/{id}"
DESCARGA = "https://archive.org/download/{id}/{nombre}"
CAMPOS = ["identifier", "title", "creator", "language", "year"]


def _formato(nombre_formato: str) -> str | None:
    if nombre_formato == "EPUB":
        return "epub"
    if nombre_formato in ("Text PDF", "Additional Text PDF"):
        return "pdf"
    return None


class InternetArchive:
    nombre = "Internet Archive"

    async def _archivos(self, cliente: httpx.AsyncClient, identificador: str) -> list[Archivo]:
        try:
            datos = await pedir_json(cliente, METADATOS.format(id=identificador))
            archivos = []
            for f in datos.get("files", []):
                formato = _formato(f.get("format", ""))
                if formato:
                    tamano = int(f["size"]) if str(f.get("size", "")).isdigit() else None
                    url = DESCARGA.format(id=identificador, nombre=quote(f["name"]))
                    archivos.append(Archivo(formato, url, self.nombre, tamano))
            return archivos
        except (ErrorFuente, AttributeError, KeyError, TypeError):
            return []

    async def buscar(self, consulta: str, cliente: httpx.AsyncClient, limite: int) -> list[Resultado]:
        datos = await pedir_json(
            cliente,
            BUSQUEDA,
            {
                "q": f"({consulta}) AND mediatype:texts AND -access-restricted-item:true",
                "fl[]": CAMPOS,
                "rows": limite,
                "output": "json",
            },
        )
        try:
            docs = datos["response"]["docs"][:limite]
            archivos = await asyncio.gather(*(self._archivos(cliente, d["identifier"]) for d in docs))
            resultados = []
            for doc, lista in zip(docs, archivos):
                anio = str(doc.get("year", ""))
                idiomas = como_lista(doc.get("language"))
                resultados.append(
                    Resultado(
                        titulo=doc["title"],
                        autores=[str(a) for a in como_lista(doc.get("creator"))],
                        fuente=self.nombre,
                        pagina=f"https://archive.org/details/{doc['identifier']}",
                        archivos=lista,
                        idioma=codigo_idioma(idiomas[0]) if idiomas else None,
                        anio=int(anio[:4]) if anio[:4].isdigit() else None,
                    )
                )
            return resultados
        except (KeyError, TypeError) as error:
            raise ErrorFuente(f"Internet Archive: respuesta inesperada ({error})") from error
