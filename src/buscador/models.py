"""Tipos de datos compartidos por las fuentes, la búsqueda y la API."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Formato = Literal["epub", "pdf"]


class ErrorFuente(Exception):
    """Una fuente no respondió o devolvió algo inesperado."""


@dataclass(frozen=True)
class Archivo:
    formato: Formato
    url: str
    fuente: str
    tamano: int | None = None


@dataclass
class Resultado:
    titulo: str
    autores: list[str]
    fuente: str
    pagina: str | None
    archivos: list[Archivo]
    idioma: str | None = None
    anio: int | None = None
    isbn: str | None = None
    verificado: bool = True


@dataclass
class Grupo:
    titulo: str
    autores: list[str]
    idioma: str | None
    anio: int | None
    isbn: str | None
    fuentes: list[str] = field(default_factory=list)
    paginas: dict[str, str] = field(default_factory=dict)
    archivos: list[Archivo] = field(default_factory=list)
    verificado: bool = True
