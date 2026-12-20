"""API local (FastAPI) y página del buscador. Solo para uso en 127.0.0.1."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .busqueda import Filtros, buscar_todo, enlaces_externos
from .config import Config, cargar_config
from .conversion import (
    ArchivoConDRM,
    CalibreNoEncontrado,
    ErrorConversion,
    PdfSinTexto,
    buscar_calibre,
    convertir,
)
from .descargas import ErrorDescarga, descargar, nombre_seguro
from .fuentes import construir_fuentes
from .fuentes.base import Fuente, crear_cliente
from .web import BuscadorWeb

ESTATICOS = Path(__file__).parent / "static"
AVISO_PDF_A_EPUB = "La conversión de PDF a EPUB puede dejar el formato desordenado (columnas, tablas, notas al pie)."


class PedidoDescarga(BaseModel):
    url: str
    formato: Literal["epub", "pdf"]
    titulo: str = Field(min_length=1)
    autores: list[str] = []


class PedidoConversion(BaseModel):
    ruta: str
    destino: Literal["epub", "pdf"]


def crear_app(config: Config | None = None, fuentes: list[Fuente] | None = None) -> FastAPI:
    config = config or cargar_config()
    fuentes = fuentes if fuentes is not None else construir_fuentes(config)
    locales = {f"127.0.0.1:{config.puerto}", f"localhost:{config.puerto}"}
    origenes = {f"http://{h}" for h in locales}

    @asynccontextmanager
    async def vida(app: FastAPI):
        app.state.cliente = crear_cliente()
        yield
        await app.state.cliente.aclose()

    app = FastAPI(title="Buscador de libros EPUB y PDF", lifespan=vida)

    @app.middleware("http")
    async def solo_local(request: Request, siguiente):
        origen = request.headers.get("origin")
        if request.headers.get("host") not in locales or (origen is not None and origen not in origenes):
            return JSONResponse({"detail": "Acceso no permitido"}, status_code=403)
        return await siguiente(request)

    @app.get("/api/estado")
    async def estado():
        return {
            "calibre": buscar_calibre(config.calibre_ruta) is not None,
            "web": bool(config.brave_clave),
            "fuentes": [f.nombre for f in fuentes],
        }

    @app.get("/api/buscar")
    async def buscar(
        request: Request,
        q: str = "",
        idioma: str | None = None,
        formato: Literal["epub", "pdf"] | None = None,
        web: int = 0,
        fuentes_elegidas: str | None = Query(None, alias="fuentes"),
    ):
        if not q.strip():
            raise HTTPException(400, "Escribe algo para buscar")
        elegidas = list(fuentes)
        if fuentes_elegidas:
            nombres = {n.strip() for n in fuentes_elegidas.split(",")}
            elegidas = [f for f in fuentes if f.nombre in nombres]
        if web:
            if not config.brave_clave:
                raise HTTPException(400, "La búsqueda web necesita tu clave de Brave Search en config.toml")
            elegidas.append(BuscadorWeb(config.brave_clave, config.dominios_excluidos))
        respuesta = await buscar_todo(
            q,
            elegidas,
            request.app.state.cliente,
            timeout=config.timeout,
            limite=config.max_por_fuente,
            filtros=Filtros(idioma=idioma or None, formato=formato),
        )
        return {
            "grupos": [asdict(g) for g in respuesta.grupos],
            "avisos": respuesta.avisos,
            "enlaces_externos": enlaces_externos(q.strip()),
        }

    @app.post("/api/descargar")
    async def descargar_archivo(pedido: PedidoDescarga, request: Request):
        nombre = nombre_seguro(pedido.autores, pedido.titulo, pedido.formato)
        try:
            ruta = await descargar(pedido.url, pedido.formato, nombre, config.carpeta_descargas, request.app.state.cliente)
        except ErrorDescarga as error:
            raise HTTPException(422, str(error)) from error
        return {"ruta": str(ruta)}

    @app.post("/api/convertir")
    async def convertir_archivo(pedido: PedidoConversion):
        ruta = Path(pedido.ruta).resolve()
        if not ruta.is_relative_to(config.carpeta_descargas.resolve()) or not ruta.is_file():
            raise HTTPException(400, "El archivo debe estar en la carpeta de descargas")
        try:
            salida = await asyncio.to_thread(
                convertir, ruta, pedido.destino, config.carpeta_convertidos, buscar_calibre(config.calibre_ruta)
            )
        except (CalibreNoEncontrado, ArchivoConDRM, PdfSinTexto, ErrorConversion) as error:
            raise HTTPException(422, str(error)) from error
        aviso = AVISO_PDF_A_EPUB if ruta.suffix.lower() == ".pdf" else None
        return {"ruta": str(salida), "aviso": aviso}

    @app.get("/")
    async def raiz():
        return FileResponse(ESTATICOS / "index.html")

    app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")
    return app
