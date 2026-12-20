"""Fuentes de libros. `construir_fuentes` arma la lista según la configuración."""
from __future__ import annotations

from ..config import Config
from .base import Fuente
from .google_books import GoogleBooks
from .gutenberg import Gutenberg
from .internet_archive import InternetArchive
from .oapen_doab import Doab, Oapen
from .open_library import OpenLibrary
from .wikisource import Wikisource


def construir_fuentes(config: Config) -> list[Fuente]:
    return [
        Gutenberg(),
        InternetArchive(),
        OpenLibrary(),
        GoogleBooks(config.google_books_clave),
        Oapen(),
        Doab(),
        Wikisource(config.wikisource_idiomas),
    ]
