"""Fuentes de libros. `construir_fuentes` arma la lista según la configuración."""
from __future__ import annotations

from ..config import Config
from .base import Fuente
from .gutenberg import Gutenberg
from .internet_archive import InternetArchive
from .open_library import OpenLibrary


def construir_fuentes(config: Config) -> list[Fuente]:
    return [Gutenberg(), InternetArchive(), OpenLibrary()]
