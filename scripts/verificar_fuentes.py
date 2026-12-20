"""Comprueba en vivo qué fuentes responden de verdad.

Uso:  python scripts/verificar_fuentes.py "don quijote"
Imprime una línea por fuente y termina con código 1 si alguna falló.
"""
from __future__ import annotations

import asyncio
import sys
import time

from buscador.config import cargar_config
from buscador.fuentes import construir_fuentes
from buscador.fuentes.base import Fuente, crear_cliente
from buscador.web import BuscadorWeb


async def _probar(fuente: Fuente, consulta: str, cliente, timeout: float, limite: int) -> tuple[str, bool]:
    inicio = time.perf_counter()
    try:
        resultados = await asyncio.wait_for(fuente.buscar(consulta, cliente, limite), timeout)
    except Exception as error:  # cualquier fallo se informa, no se oculta
        motivo = str(error) or type(error).__name__
        return f"{fuente.nombre} · ERROR · {motivo}", False
    segundos = time.perf_counter() - inicio
    con_archivo = sum(1 for r in resultados if r.archivos)
    primero = resultados[0].titulo if resultados else "(sin resultados)"
    return f"{fuente.nombre} · {len(resultados)} resultados · {con_archivo} con archivo · {primero} · {segundos:.1f} s", True


async def main(argv: list[str], fuentes: list[Fuente] | None = None) -> int:
    consulta = " ".join(argv).strip() or "don quijote"
    config = cargar_config()
    if fuentes is None:
        fuentes = construir_fuentes(config)
        if config.brave_clave:
            fuentes.append(BuscadorWeb(config.brave_clave, config.dominios_excluidos))
    async with crear_cliente() as cliente:
        salidas = await asyncio.gather(
            *(_probar(f, consulta, cliente, config.timeout, config.max_por_fuente) for f in fuentes)
        )
    for linea, _ in salidas:
        print(linea)
    return 0 if all(ok for _, ok in salidas) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
