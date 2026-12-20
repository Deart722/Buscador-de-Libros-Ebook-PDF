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


_IDIOMAS_3A2 = {
    "spa": "es", "eng": "en", "fre": "fr", "fra": "fr", "ger": "de", "deu": "de",
    "ita": "it", "por": "pt", "lat": "la", "cat": "ca", "glg": "gl", "eus": "eu",
}


def codigo_idioma(valor: str | None) -> str | None:
    """Convierte códigos de idioma de 3 letras (spa) a 2 letras (es)."""
    if not valor:
        return None
    valor = valor.strip().lower()
    return _IDIOMAS_3A2.get(valor, valor[:2] if len(valor) == 2 else valor)


def como_lista(valor) -> list:
    """Muchas APIs devuelven un texto o una lista según el caso."""
    if valor is None:
        return []
    return valor if isinstance(valor, list) else [valor]


USER_AGENT = "buscador-libros/0.1"


def crear_cliente() -> httpx.AsyncClient:
    """Cliente HTTP común: nombre genérico, sin datos personales."""
    return httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30.0)
