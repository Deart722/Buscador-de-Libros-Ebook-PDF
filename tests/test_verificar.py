import importlib.util
from pathlib import Path

from buscador.models import Archivo, ErrorFuente, Resultado

RUTA = Path(__file__).parent.parent / "scripts" / "verificar_fuentes.py"


def cargar_script():
    spec = importlib.util.spec_from_file_location("verificar_fuentes", RUTA)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class Buena:
    nombre = "Fuente buena"

    async def buscar(self, consulta, cliente, limite):
        return [
            Resultado("Don Quijote", ["Cervantes"], self.nombre, None, [Archivo("epub", "https://x/q.epub", self.nombre)]),
            Resultado("Otro", [], self.nombre, None, []),
        ]


class Mala:
    nombre = "Fuente mala"

    async def buscar(self, consulta, cliente, limite):
        raise ErrorFuente("HTTP 500")


async def test_imprime_una_linea_por_fuente(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    await cargar_script().main(["quijote"], fuentes=[Buena(), Mala()])
    lineas = capsys.readouterr().out.strip().splitlines()
    assert len(lineas) == 2
    assert lineas[0].startswith("Fuente buena · 2 resultados · 1 con archivo · Don Quijote · ")
    assert lineas[1].startswith("Fuente mala · ERROR · ") and "HTTP 500" in lineas[1]


async def test_codigo_0_si_todas_responden_y_1_si_alguna_falla(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    script = cargar_script()
    assert await script.main(["x"], fuentes=[Buena()]) == 0
    assert await script.main(["x"], fuentes=[Buena(), Mala()]) == 1
