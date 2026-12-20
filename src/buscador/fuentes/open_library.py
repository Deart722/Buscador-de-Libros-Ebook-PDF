"""Open Library: aporta ISBN y el enlace al ejemplar digital en Internet Archive."""
from __future__ import annotations

import httpx

from ..models import ErrorFuente, Resultado
from .base import codigo_idioma, pedir_json

URL = "https://openlibrary.org/search.json"
CAMPOS = "title,author_name,first_publish_year,language,isbn,ia"


def _isbn(lista: list[str]) -> str | None:
    for isbn in lista:
        if len(isbn) == 13:
            return isbn
    return lista[0] if lista else None


class OpenLibrary:
    nombre = "Open Library"

    async def buscar(self, consulta: str, cliente: httpx.AsyncClient, limite: int) -> list[Resultado]:
        datos = await pedir_json(cliente, URL, {"q": consulta, "fields": CAMPOS, "limit": limite})
        try:
            resultados = []
            for doc in datos["docs"]:
                ia = doc.get("ia") or []
                if not ia:
                    continue
                idiomas = doc.get("language") or []
                resultados.append(
                    Resultado(
                        titulo=doc["title"],
                        autores=list(doc.get("author_name") or []),
                        fuente=self.nombre,
                        pagina=f"https://archive.org/details/{ia[0]}",
                        archivos=[],
                        idioma=codigo_idioma(idiomas[0]) if idiomas else None,
                        anio=doc.get("first_publish_year"),
                        isbn=_isbn(doc.get("isbn") or []),
                    )
                )
            return resultados[:limite]
        except (KeyError, TypeError) as error:
            raise ErrorFuente(f"Open Library: respuesta inesperada ({error})") from error
