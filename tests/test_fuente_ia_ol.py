import json
from pathlib import Path

import httpx
import pytest
import respx

from buscador.fuentes.internet_archive import InternetArchive
from buscador.fuentes.open_library import OpenLibrary
from buscador.models import ErrorFuente

F = Path(__file__).parent / "fixtures"
cargar = lambda n: json.loads((F / n).read_text(encoding="utf-8"))
IA_BUSQUEDA = "https://archive.org/advancedsearch.php"
OL_BUSQUEDA = "https://openlibrary.org/search.json"


async def ejecutar(fuente, consulta="quijote", limite=10):
    async with httpx.AsyncClient() as cliente:
        return await fuente.buscar(consulta, cliente, limite)


def mock_ia(metadata_otro=None):
    ruta = respx.get(IA_BUSQUEDA).mock(return_value=httpx.Response(200, json=cargar("ia_search.json")))
    respx.get("https://archive.org/metadata/donquijote00cerv").mock(
        return_value=httpx.Response(200, json=cargar("ia_metadata.json"))
    )
    respx.get("https://archive.org/metadata/sinformato01").mock(
        return_value=metadata_otro or httpx.Response(200, json={"files": []})
    )
    return ruta


@respx.mock
async def test_ia_extrae_epub_y_pdf_con_tamano():
    mock_ia()
    quijote = (await ejecutar(InternetArchive()))[0]
    assert quijote.pagina == "https://archive.org/details/donquijote00cerv"
    assert quijote.idioma == "es"
    assert quijote.anio == 1905
    por_formato = {a.formato: a for a in quijote.archivos}
    assert set(por_formato) == {"epub", "pdf"}
    assert por_formato["epub"].url == "https://archive.org/download/donquijote00cerv/don%20quijote.epub"
    assert por_formato["epub"].tamano == 123456
    assert por_formato["epub"].fuente == "Internet Archive"


@respx.mock
async def test_ia_ignora_fallo_de_metadatos():
    mock_ia(metadata_otro=httpx.Response(500))
    resultados = await ejecutar(InternetArchive())
    assert len(resultados) == 2
    assert len(resultados[0].archivos) == 2
    assert resultados[1].archivos == []


@respx.mock
async def test_ia_excluye_prestamo_en_la_consulta():
    ruta = mock_ia()
    await ejecutar(InternetArchive(), consulta="cañón & luz")
    q = ruta.calls.last.request.url.params["q"]
    assert "-access-restricted-item:true" in q
    assert "cañón & luz" in q


@respx.mock
async def test_ia_error_en_la_busqueda_lanza_ErrorFuente():
    respx.get(IA_BUSQUEDA).mock(return_value=httpx.Response(503))
    with pytest.raises(ErrorFuente):
        await ejecutar(InternetArchive())


@respx.mock
async def test_open_library_devuelve_isbn13_y_pagina_sin_archivos():
    respx.get(OL_BUSQUEDA).mock(return_value=httpx.Response(200, json=cargar("open_library.json")))
    resultados = await ejecutar(OpenLibrary())
    assert len(resultados) == 1  # el que no tiene ejemplar digital se omite
    r = resultados[0]
    assert r.isbn == "9788420412146"
    assert r.pagina == "https://archive.org/details/donquijote00cerv"
    assert r.archivos == []
    assert r.anio == 1605
    assert r.idioma == "es"


@respx.mock
async def test_open_library_error_lanza_ErrorFuente():
    respx.get(OL_BUSQUEDA).mock(return_value=httpx.Response(500))
    with pytest.raises(ErrorFuente):
        await ejecutar(OpenLibrary())
