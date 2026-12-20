"""Lectura de config.toml con valores por defecto."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DOMINIOS_EXCLUIDOS = [
    "libgen", "z-lib", "zlibrary", "1lib", "b-ok",
    "annas-archive", "sci-hub", "pdfdrive", "oceanofpdf",
]


@dataclass
class Config:
    carpeta_descargas: Path = field(default_factory=lambda: Path.home() / "Libros" / "descargas")
    carpeta_convertidos: Path = field(default_factory=lambda: Path.home() / "Libros" / "convertidos")
    timeout: float = 8.0
    max_por_fuente: int = 10
    puerto: int = 8000
    brave_clave: str | None = None
    google_books_clave: str | None = None
    calibre_ruta: str | None = None
    wikisource_idiomas: list[str] = field(default_factory=lambda: ["es", "en"])
    dominios_excluidos: list[str] = field(default_factory=lambda: list(DOMINIOS_EXCLUIDOS))


def _clave(tabla: dict, nombre: str) -> str | None:
    valor = tabla.get(nombre, {}).get("clave") if nombre != "calibre" else tabla.get(nombre, {}).get("ruta")
    return valor or None


def cargar_config(ruta: Path | None = None) -> Config:
    """Lee `ruta` (o ./config.toml). Sin archivo, devuelve los valores por defecto."""
    ruta = Path(ruta) if ruta else Path.cwd() / "config.toml"
    c = Config()
    if not ruta.is_file():
        return c
    datos = tomllib.loads(ruta.read_text(encoding="utf-8"))
    if "carpeta_descargas" in datos:
        c.carpeta_descargas = Path(datos["carpeta_descargas"]).expanduser()
    if "carpeta_convertidos" in datos:
        c.carpeta_convertidos = Path(datos["carpeta_convertidos"]).expanduser()
    c.timeout = float(datos.get("timeout", c.timeout))
    c.max_por_fuente = int(datos.get("max_por_fuente", c.max_por_fuente))
    c.puerto = int(datos.get("puerto", c.puerto))
    c.wikisource_idiomas = list(datos.get("wikisource_idiomas", c.wikisource_idiomas))
    c.dominios_excluidos = list(datos.get("dominios_excluidos", c.dominios_excluidos))
    c.brave_clave = _clave(datos, "brave")
    c.google_books_clave = _clave(datos, "google_books")
    c.calibre_ruta = _clave(datos, "calibre")
    return c
