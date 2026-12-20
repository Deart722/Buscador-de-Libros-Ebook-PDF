"""Conversión EPUB <-> PDF con Calibre (`ebook-convert`)."""
from __future__ import annotations

import re
import shutil
import subprocess
import zipfile
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from .models import Formato

CALIBRE_DESCARGA = "https://calibre-ebook.com/download"
RUTAS_WINDOWS = [
    r"C:\Program Files\Calibre2\ebook-convert.exe",
    r"C:\Program Files (x86)\Calibre2\ebook-convert.exe",
]
# Ofuscación de fuentes: es normal en EPUB y no es DRM.
ALGORITMOS_DE_FUENTES = {
    "http://www.idpf.org/2008/embedding",
    "http://ns.adobe.com/pdf/enc#RC",
}


class CalibreNoEncontrado(Exception):
    pass


class ArchivoConDRM(Exception):
    pass


class PdfSinTexto(Exception):
    pass


class ErrorConversion(Exception):
    pass


def buscar_calibre(ruta_config: str | None) -> str | None:
    if ruta_config and Path(ruta_config).is_file():
        return ruta_config
    encontrado = shutil.which("ebook-convert")
    if encontrado:
        return encontrado
    return next((r for r in RUTAS_WINDOWS if Path(r).is_file()), None)


def _revisar_epub(ruta: Path) -> None:
    try:
        with zipfile.ZipFile(ruta) as z:
            if "META-INF/encryption.xml" not in z.namelist():
                return
            xml = z.read("META-INF/encryption.xml").decode("utf-8", "replace")
    except zipfile.BadZipFile as error:
        raise ErrorConversion("El EPUB está dañado.") from error
    algoritmos = set(re.findall(r'Algorithm="([^"]+)"', xml))
    if algoritmos - ALGORITMOS_DE_FUENTES:
        raise ArchivoConDRM("Este EPUB tiene protección DRM. No se puede convertir.")


def _revisar_pdf(ruta: Path) -> None:
    try:
        lector = PdfReader(ruta)
        if lector.is_encrypted and not lector.decrypt(""):
            raise ArchivoConDRM("Este PDF está protegido con contraseña o DRM. No se puede convertir.")
        paginas = lector.pages[:5]
        if not any((p.extract_text() or "").strip() for p in paginas):
            raise PdfSinTexto(
                "Este PDF no tiene texto (parece escaneado). Sin OCR no se puede convertir a EPUB."
            )
    except PyPdfError as error:
        raise ErrorConversion(f"El PDF está dañado o no se pudo leer: {error}") from error


def convertir(origen: Path, destino: Formato, carpeta: Path, calibre: str | None) -> Path:
    if not calibre:
        raise CalibreNoEncontrado(
            f"No encuentro Calibre. Instálalo desde {CALIBRE_DESCARGA} o indica la ruta de "
            "ebook-convert en config.toml."
        )
    origen = Path(origen)
    formato_origen = origen.suffix.lower().lstrip(".")
    if formato_origen not in ("epub", "pdf"):
        raise ErrorConversion("Solo se pueden convertir archivos EPUB o PDF.")
    if formato_origen == destino:
        raise ErrorConversion(f"El archivo ya es {destino.upper()}.")
    (_revisar_epub if formato_origen == "epub" else _revisar_pdf)(origen)

    carpeta.mkdir(parents=True, exist_ok=True)
    salida = carpeta / f"{origen.stem}.{destino}"
    try:
        proceso = subprocess.run(
            [calibre, str(origen), str(salida)], capture_output=True, text=True, timeout=600
        )
    except subprocess.TimeoutExpired as error:
        raise ErrorConversion("Calibre tardó demasiado (más de 10 minutos).") from error
    except OSError as error:
        raise ErrorConversion(f"No se pudo ejecutar Calibre: {error}") from error
    if proceso.returncode != 0:
        lineas = [l for l in (proceso.stderr or proceso.stdout).splitlines() if l.strip()]
        raise ErrorConversion(f"Calibre falló: {lineas[-1] if lineas else 'sin detalles'}")
    if not salida.exists():
        raise ErrorConversion("Calibre terminó pero no creó el archivo.")
    return salida
