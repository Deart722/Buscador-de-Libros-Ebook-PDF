import asyncio

import httpx

from buscador.busqueda import Filtros, buscar_todo, enlaces_externos
from buscador.models import Archivo, ErrorFuente, Resultado


class Falsa:
    def __init__(self, nombre, resultados=(), espera=0.0, error=None):
        self.nombre = nombre
        self.resultados = list(resultados)
        self.espera = espera
        self.error = error
        self.llamadas = 0

    async def buscar(self, consulta, cliente, limite):
        self.llamadas += 1
        await asyncio.sleep(self.espera)
        if self.error:
            raise self.error
        return self.resultados


def libro(titulo, autor, fuente, formato=None, idioma=None):
    archivos = [Archivo(formato, f"https://x/{titulo}.{formato}", fuente)] if formato else []
    return Resultado(titulo, [autor], fuente, None, archivos, idioma=idioma)


async def buscar(fuentes, consulta="libro", filtros=Filtros(), timeout=1.0):
    async with httpx.AsyncClient() as cliente:
        return await buscar_todo(consulta, fuentes, cliente, timeout=timeout, limite=10, filtros=filtros)


async def test_consulta_vacia_no_llama_a_ninguna_fuente():
    f = Falsa("A", [libro("L", "X Y", "A")])
    for consulta in ("", "   "):
        r = await buscar([f], consulta)
        assert r.grupos == [] and r.avisos == []
    assert f.llamadas == 0


async def test_fuente_lenta_da_aviso_y_el_resto_responde():
    lenta = Falsa("Internet Archive", espera=1.0)
    rapida = Falsa("Project Gutenberg", [libro("Don Quijote", "Miguel Cervantes", "Project Gutenberg", "epub")])
    r = await buscar([lenta, rapida], timeout=0.05)
    assert r.avisos == ["Internet Archive no respondió"]
    assert [g.titulo for g in r.grupos] == ["Don Quijote"]


async def test_fuente_con_error_da_aviso():
    r = await buscar([Falsa("OAPEN", error=ErrorFuente("500")), Falsa("DOAB", error=RuntimeError("raro"))])
    assert r.avisos == ["OAPEN no respondió", "DOAB no respondió"]


async def test_todas_fallan_devuelve_cero_grupos_y_un_aviso_por_fuente():
    fuentes = [Falsa(n, error=ErrorFuente("x")) for n in ("A", "B", "C")]
    r = await buscar(fuentes)
    assert r.grupos == []
    assert len(r.avisos) == 3


async def test_fusiona_resultados_de_varias_fuentes():
    a = Falsa("A", [libro("Don Quijote", "Miguel de Cervantes", "A", "epub")])
    b = Falsa("B", [libro("Don Quijote", "Cervantes, Miguel de", "B", "pdf")])
    r = await buscar([a, b])
    assert len(r.grupos) == 1
    assert r.grupos[0].fuentes == ["A", "B"]


async def test_filtro_formato_descarta_grupos_sin_ese_formato():
    f = Falsa("A", [libro("Uno", "Ana Pérez", "A", "epub"), libro("Dos", "Luis Gómez", "A", "pdf"), libro("Tres", "Eva Ruiz", "A")])
    r = await buscar([f], filtros=Filtros(formato="pdf"))
    assert [g.titulo for g in r.grupos] == ["Dos"]


async def test_filtro_idioma_conserva_los_de_idioma_desconocido():
    f = Falsa("A", [libro("Uno", "Ana Pérez", "A", idioma="es"), libro("Dos", "Luis Gómez", "A", idioma="en"), libro("Tres", "Eva Ruiz", "A")])
    r = await buscar([f], filtros=Filtros(idioma="es"))
    assert sorted(g.titulo for g in r.grupos) == ["Tres", "Uno"]


def test_enlaces_externos_codifican_la_consulta():
    consulta = "cañón & luz"
    enlaces = enlaces_externos(consulta)
    assert [e["nombre"] for e in enlaces] == ["Standard Ebooks", "HathiTrust", "Biblioteca Virtual Miguel de Cervantes"]
    for e in enlaces:
        assert " " not in e["url"]
        assert consulta in httpx.URL(e["url"]).params.values()


async def test_descarta_enlaces_que_no_son_http():
    """Un enlace `javascript:` de una fuente ajena ejecutaría código al pulsarlo en la página."""
    malo = Resultado(
        "Libro", ["Ana Pérez"], "A", "javascript:alert(1)",
        [Archivo("pdf", "javascript:alert(1)", "A"), Archivo("pdf", "https://x/ok.pdf", "A")],
    )
    r = await buscar([Falsa("A", [malo])])
    assert r.grupos[0].paginas == {}
    assert [a.url for a in r.grupos[0].archivos] == ["https://x/ok.pdf"]
