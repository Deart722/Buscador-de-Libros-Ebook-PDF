"""Descarga de archivos con nombres válidos en Windows y comprobación del formato."""
from __future__ import annotations

import os
import re
import zipfile
from pathlib import Path
from urllib.parse import urlparse

import httpx

from .models import Formato

MAX_NOMBRE = 150
MAX_BYTES = 500 * 1024 * 1024
_PROHIBIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVADOS = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


class ErrorDescarga(Exception):
    """No se pudo bajar el archivo o no es lo que prometía ser."""


def nombre_seguro(autores: list[str], titulo: str, formato: str) -> str:
    """`Autor - Título.ext`, válido en Windows y de longitud razonable."""
    base = f"{autores[0]} - {titulo}" if autores else titulo
    base = re.sub(r"\s+", " ", _PROHIBIDOS.sub(" ", base)).strip(" .")
    base = base[: MAX_NOMBRE - len(formato) - 1].rstrip(" .") or "libro"
    if base.split(".")[0].upper() in _RESERVADOS:
        base = "_" + base
    return f"{base}.{formato}"


def _es_valido(ruta: Path, formato: Formato) -> bool:
    if formato == "pdf":
        with ruta.open("rb") as f:
            return b"%PDF-" in f.read(1024)
    if not zipfile.is_zipfile(ruta):
        return False
    with zipfile.ZipFile(ruta) as z:
        return "mimetype" in z.namelist() and z.read("mimetype").strip() == b"application/epub+zip"


async def descargar(
    url: str, formato: Formato, nombre: str, carpeta: Path, cliente: httpx.AsyncClient
) -> Path:
    if urlparse(url).scheme not in ("http", "https"):
        raise ErrorDescarga("Solo se pueden descargar enlaces http o https.")
    if Path(nombre).name != nombre or not nombre:
        raise ErrorDescarga("El nombre del archivo no es válido.")
    destino = carpeta / nombre
    if destino.exists():
        return destino
    carpeta.mkdir(parents=True, exist_ok=True)
    parcial = carpeta / f"{nombre}.part"
    try:
        total = 0
        async with cliente.stream("GET", url) as respuesta:
            respuesta.raise_for_status()
            with parcial.open("wb") as f:
                async for trozo in respuesta.aiter_bytes():
                    total += len(trozo)
                    if total > MAX_BYTES:
                        raise ErrorDescarga("El archivo supera los 500 MB.")
                    f.write(trozo)
        if not _es_valido(parcial, formato):
            raise ErrorDescarga(f"El enlace no devolvió un {formato.upper()} válido (puede ser una página de error).")
        os.replace(parcial, destino)
        return destino
    except httpx.HTTPError as error:
        raise ErrorDescarga(f"No se pudo descargar el archivo: {error}") from error
    finally:
        parcial.unlink(missing_ok=True)
