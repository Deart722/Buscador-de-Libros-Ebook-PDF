import json
from pathlib import Path

import httpx
import pytest
import respx

from buscador.config import Config
from buscador.fuentes import construir_fuentes
from buscador.fuentes.google_books import GoogleBooks
from buscador.fuentes.oapen_doab import Doab, Oapen
from buscador.fuentes.wikisource import Wikisource
from buscador.models import ErrorFuente

F = Path(__file__).parent / "fixtures"
cargar = lambda n: json.loads((F / n).read_text(encoding="utf-8"))
GB = "https://www.googleapis.com/books/v1/volumes"
WS_ES = "https://es.wikisource.org/w/api.php"
WS_EN = "https://en.wikisource.org/w/api.php"


async def ejecutar(fuente, consulta="x", limite=10):
    async with httpx.AsyncClient() as cliente:
        return await fuente.buscar(consulta, cliente, limite)


@respx.mock
async def test_google_books_solo_con_descarga_disponible():
    respx.get(GB).mock(return_value=httpx.Response(200, json=cargar("google_books.json")))
    dom, sin = await ejecutar(GoogleBooks())
    assert [a.formato for a in dom.archivos] == ["epub"]
    assert dom.isbn == "9788535902778"
    assert dom.anio == 1899
    assert dom.idioma == "pt"
    assert dom.pagina == "https://books.google.com/books?id=abc"
    assert sin.archivos == []  # el PDF figura disponible pero no trae enlace


@respx.mock
async def test_google_books_sin_clave_no_envia_key_y_pide_gratuitos():
    ruta = respx.get(GB).mock(return_value=httpx.Response(200, json=cargar("google_books.json")))
    await ejecutar(GoogleBooks())
    params = ruta.calls.last.request.url.params
    assert "key" not in params
    assert params["filter"] == "free-ebooks"


@respx.mock
async def test_google_books_con_clave_la_envia():
    ruta = respx.get(GB).mock(return_value=httpx.Response(200, json=cargar("google_books.json")))
    await ejecutar(GoogleBooks("K123"))
    assert ruta.calls.last.request.url.params["key"] == "K123"


@respx.mock
async def test_google_books_sin_resultados_devuelve_lista_vacia():
    respx.get(GB).mock(return_value=httpx.Response(200, json={"totalItems": 0}))
    assert await ejecutar(GoogleBooks()) == []


@respx.mock
async def test_oapen_extrae_pdf_de_bitstreams():
    respx.get("https://library.oapen.org/rest/search").mock(return_value=httpx.Response(200, json=cargar("oapen.json")))
    (libro,) = await ejecutar(Oapen())
    assert libro.autores == ["Ana Pérez", "Luis Gómez"]
    assert libro.isbn == "9781234567897"
    assert libro.anio == 2019
    assert libro.idioma == "en"
    assert libro.pagina == "https://library.oapen.org/handle/20.500.12657/1234"
    (pdf,) = libro.archivos
    assert pdf.formato == "pdf"
    assert pdf.url == "https://library.oapen.org/bitstream/handle/20.500.12657/1234/libro.pdf?sequence=1"
    assert pdf.tamano == 4096
    assert pdf.fuente == "OAPEN"


@respx.mock
async def test_doab_usa_su_propio_dominio():
    ruta = respx.get("https://directory.doabooks.org/rest/search").mock(
        return_value=httpx.Response(200, json=cargar("oapen.json"))
    )
    (libro,) = await ejecutar(Doab())
    assert ruta.called
    assert libro.fuente == "DOAB"
    assert libro.archivos[0].url.startswith("https://directory.doabooks.org/")


@respx.mock
async def test_wikisource_busca_en_cada_idioma():
    es = respx.get(WS_ES).mock(return_value=httpx.Response(200, json=cargar("wikisource.json")))
    en = respx.get(WS_EN).mock(return_value=httpx.Response(200, json=cargar("wikisource.json")))
    resultados = await ejecutar(Wikisource(["es", "en"]))
    assert es.called and en.called
    assert len(resultados) == 4
    assert {r.idioma for r in resultados} == {"es", "en"}
    assert resultados[0].pagina == "https://es.wikisource.org/wiki/Don_Quijote_de_la_Mancha"


@respx.mock
async def test_wikisource_consulta_con_caracteres_especiales():
    ruta = respx.get(WS_ES).mock(return_value=httpx.Response(200, json=cargar("wikisource.json")))
    resultados = await ejecutar(Wikisource(["es"]), consulta='cañón & "luz" #1')
    assert ruta.calls.last.request.url.params["srsearch"] == 'cañón & "luz" #1'
    exportador = httpx.URL(resultados[1].archivos[0].url)
    assert exportador.host == "ws-export.wmcloud.org"
    assert exportador.params["page"] == "Rimas & Leyendas #1"
    assert exportador.params["format"] == "epub"
    assert exportador.params["lang"] == "es"


@respx.mock
async def test_wikisource_un_idioma_caido_no_tumba_a_los_demas():
    respx.get(WS_ES).mock(return_value=httpx.Response(500))
    respx.get(WS_EN).mock(return_value=httpx.Response(200, json=cargar("wikisource.json")))
    assert len(await ejecutar(Wikisource(["es", "en"]))) == 2


@respx.mock
@pytest.mark.parametrize("fuente", [GoogleBooks(), Oapen(), Doab(), Wikisource(["es"])])
async def test_cada_fuente_lanza_ErrorFuente_ante_500(fuente):
    respx.route().mock(return_value=httpx.Response(500))
    with pytest.raises(ErrorFuente):
        await ejecutar(fuente)


def test_construir_fuentes_incluye_las_siete():
    nombres = [f.nombre for f in construir_fuentes(Config(google_books_clave="K"))]
    assert nombres == ["Project Gutenberg", "Internet Archive", "Open Library", "Google Books", "OAPEN", "DOAB", "Wikisource"]
