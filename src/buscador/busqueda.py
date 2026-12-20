"""Consulta todas las fuentes a la vez, con tiempo máximo, y fusiona los resultados."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field, replace
from urllib.parse import urlparse

import httpx

from .fuentes.base import Fuente
from .models import Formato, Grupo, Resultado
from .normalizar import fusionar, ordenar


@dataclass(frozen=True)
class Filtros:
    idioma: str | None = None
    formato: Formato | None = None


@dataclass
class Respuesta:
    grupos: list[Grupo] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


def _es_http(url: str | None) -> bool:
    return bool(url) and urlparse(url).scheme in ("http", "https")


def _sanear(r: Resultado) -> Resultado:
    """Quita enlaces que no sean http(s): un `javascript:` ajeno se ejecutaría al pulsarlo."""
    return replace(
        r,
        pagina=r.pagina if _es_http(r.pagina) else None,
        archivos=[a for a in r.archivos if _es_http(a.url)],
    )


def _filtrar(grupos: list[Grupo], filtros: Filtros) -> list[Grupo]:
    if filtros.idioma:
        idioma = filtros.idioma.lower()
        grupos = [g for g in grupos if g.idioma is None or g.idioma.lower() == idioma]
    if filtros.formato:
        grupos = [g for g in grupos if any(a.formato == filtros.formato for a in g.archivos)]
    return grupos


async def buscar_todo(
    consulta: str,
    fuentes: list[Fuente],
    cliente: httpx.AsyncClient,
    *,
    timeout: float,
    limite: int,
    filtros: Filtros = Filtros(),
) -> Respuesta:
    consulta = consulta.strip()
    if not consulta:
        return Respuesta()

    async def una(fuente: Fuente) -> list[Resultado]:
        return await asyncio.wait_for(fuente.buscar(consulta, cliente, limite), timeout)

    salidas = await asyncio.gather(*(una(f) for f in fuentes), return_exceptions=True)
    resultados: list[Resultado] = []
    avisos: list[str] = []
    for fuente, salida in zip(fuentes, salidas):
        if isinstance(salida, Exception):
            avisos.append(f"{fuente.nombre} no respondió")
        elif isinstance(salida, BaseException):
            raise salida
        else:
            resultados.extend(_sanear(r) for r in salida)
    grupos = ordenar(_filtrar(fusionar(resultados), filtros), consulta)
    return Respuesta(grupos, avisos)


def enlaces_externos(consulta: str) -> list[dict[str, str]]:
    """Enlaces de búsqueda en sitios sin API verificada, con la consulta ya escrita."""
    sitios = [
        ("Standard Ebooks", "https://standardebooks.org/ebooks", {"query": consulta}),
        ("HathiTrust", "https://babel.hathitrust.org/cgi/ls", {"q1": consulta, "a": "srchls", "lmt": "ft"}),
        ("Biblioteca Virtual Miguel de Cervantes", "https://www.cervantesvirtual.com/buscador/", {"q": consulta}),
    ]
    return [{"nombre": n, "url": str(httpx.URL(u, params=p))} for n, u, p in sitios]
