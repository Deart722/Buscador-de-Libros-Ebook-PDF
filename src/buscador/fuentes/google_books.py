"""Google Books: solo libros de lectura completa gratuita."""
from __future__ import annotations

import httpx

from ..models import Archivo, ErrorFuente, Resultado
from .base import codigo_idioma, pedir_json

URL = "https://www.googleapis.com/books/v1/volumes"


class GoogleBooks:
    nombre = "Google Books"

    def __init__(self, clave: str | None = None) -> None:
        self.clave = clave

    async def buscar(self, consulta: str, cliente: httpx.AsyncClient, limite: int) -> list[Resultado]:
        params: dict[str, str | int] = {"q": consulta, "filter": "free-ebooks", "maxResults": min(limite, 40)}
        if self.clave:
            params["key"] = self.clave
        datos = await pedir_json(cliente, URL, params)
        try:
            resultados = []
            for item in datos.get("items", [])[:limite]:
                info = item["volumeInfo"]
                acceso = item.get("accessInfo", {})
                archivos = []
                for formato in ("epub", "pdf"):
                    parte = acceso.get(formato) or {}
                    if parte.get("isAvailable") and parte.get("downloadLink"):
                        archivos.append(Archivo(formato, parte["downloadLink"], self.nombre))
                isbn = next(
                    (i["identifier"] for i in info.get("industryIdentifiers", []) if i.get("type") == "ISBN_13"),
                    None,
                )
                fecha = str(info.get("publishedDate", ""))[:4]
                resultados.append(
                    Resultado(
                        titulo=info["title"],
                        autores=list(info.get("authors", [])),
                        fuente=self.nombre,
                        pagina=info.get("infoLink"),
                        archivos=archivos,
                        idioma=codigo_idioma(info.get("language")),
                        anio=int(fecha) if fecha.isdigit() else None,
                        isbn=isbn,
                    )
                )
            return resultados
        except (KeyError, TypeError, AttributeError) as error:
            raise ErrorFuente(f"Google Books: respuesta inesperada ({error})") from error
