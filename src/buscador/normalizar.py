"""Normalización de textos y fusión de resultados duplicados."""
from __future__ import annotations

import re
import unicodedata

from .models import Grupo, Resultado


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes ni signos, con espacios simples."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )
    solo_palabras = re.sub(r"[^a-z0-9]+", " ", sin_tildes.lower())
    return solo_palabras.strip()


def _palabras_autor(nombre: str) -> frozenset[str]:
    if "," in nombre:
        apellido, resto = nombre.split(",", 1)
        nombre = f"{resto} {apellido}"
    return frozenset(normalizar(nombre).split())


def _autores_compatibles(a: list[str], b: list[str]) -> bool:
    if not a or not b:
        return True
    pa, pb = _palabras_autor(a[0]), _palabras_autor(b[0])
    menor, mayor = (pa, pb) if len(pa) <= len(pb) else (pb, pa)
    return len(menor) >= 2 and menor <= mayor


def _mismo_libro(grupo: Grupo, r: Resultado) -> bool:
    if grupo.isbn and r.isbn:
        return grupo.isbn == r.isbn
    return normalizar(grupo.titulo) == normalizar(r.titulo) and _autores_compatibles(
        grupo.autores, r.autores
    )


def fusionar(resultados: list[Resultado]) -> list[Grupo]:
    """Agrupa resultados que son el mismo libro, juntando fuentes y archivos."""
    grupos: list[Grupo] = []
    for r in resultados:
        grupo = next((g for g in grupos if _mismo_libro(g, r)), None)
        if grupo is None:
            grupo = Grupo(r.titulo, list(r.autores), r.idioma, r.anio, r.isbn, verificado=False)
            grupos.append(grupo)
        grupo.autores = grupo.autores or list(r.autores)
        grupo.idioma = grupo.idioma or r.idioma
        grupo.anio = grupo.anio or r.anio
        grupo.isbn = grupo.isbn or r.isbn
        if r.fuente not in grupo.fuentes:
            grupo.fuentes.append(r.fuente)
        if r.pagina:
            grupo.paginas.setdefault(r.fuente, r.pagina)
        for archivo in r.archivos:
            if archivo not in grupo.archivos:
                grupo.archivos.append(archivo)
        grupo.verificado = grupo.verificado or r.verificado
    return grupos


def ordenar(grupos: list[Grupo], consulta: str) -> list[Grupo]:
    """Primero lo que coincide con la consulta en título y autor; luego lo que está en más fuentes."""
    palabras = normalizar(consulta).split()

    def puntos(g: Grupo) -> tuple[int, int]:
        titulo = set(normalizar(g.titulo).split())
        autores = set(normalizar(" ".join(g.autores)).split())
        return (
            -sum(2 * (p in titulo) + (p in autores) for p in palabras),
            -len(g.fuentes),
        )

    return sorted(grupos, key=puntos)
