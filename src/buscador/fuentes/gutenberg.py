"""Project Gutenberg, a través de la API pública Gutendex."""
from __future__ import annotations

import httpx

from ..models import Archivo, ErrorFuente, Resultado
from .base import pedir_json

URL = "https://gutendex.com/books/"
TIPOS = {"application/epub+zip": "epub", "application/pdf": "pdf"}


class Gutenberg:
    nombre = "Project Gutenberg"

    async def buscar(self, consulta: str, cliente: httpx.AsyncClient, limite: int) -> list[Resultado]:
        datos = await pedir_json(cliente, URL, {"search": consulta})
        try:
            resultados = []
            for libro in datos["results"][:limite]:
                archivos = [
                    Archivo(TIPOS[tipo], url, self.nombre)
                    for tipo, url in libro["formats"].items()
                    if tipo in TIPOS
                ]
                idiomas = libro.get("languages") or []
                resultados.append(
                    Resultado(
                        titulo=libro["title"],
                        autores=[a["name"] for a in libro.get("authors", [])],
                        fuente=self.nombre,
                        pagina=f"https://www.gutenberg.org/ebooks/{libro['id']}",
                        archivos=archivos,
                        idioma=idiomas[0] if idiomas else None,
                    )
                )
            return resultados
        except (KeyError, TypeError) as error:
            raise ErrorFuente(f"Gutenberg: respuesta inesperada ({error})") from error
