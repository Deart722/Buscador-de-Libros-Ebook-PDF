"""Interfaz común de las fuentes y utilidades para consultarlas."""
from __future__ import annotations

from typing import Any, Protocol

import httpx

from ..models import ErrorFuente, Resultado


class Fuente(Protocol):
    nombre: str

    async def buscar(
        self, consulta: str, cliente: httpx.AsyncClient, limite: int
    ) -> list[Resultado]: ...


async def pedir_json(
    cliente: httpx.AsyncClient,
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    """GET que devuelve JSON; cualquier fallo se convierte en ErrorFuente."""
    try:
        respuesta = await cliente.get(url, params=params, headers=headers)
        respuesta.raise_for_status()
        return respuesta.json()
    except (httpx.HTTPError, ValueError) as error:
        raise ErrorFuente(f"{url}: {error}") from error
