import json
from pathlib import Path

import httpx
import pytest
import respx

from buscador.fuentes.gutenberg import Gutenberg
from buscador.models import ErrorFuente

URL = "https://gutendex.com/books/"
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "gutenberg.json").read_text(encoding="utf-8"))


async def buscar(consulta="quijote", limite=10):
    async with httpx.AsyncClient() as cliente:
        return await Gutenberg().buscar(consulta, cliente, limite)


@respx.mock
async def test_devuelve_epub_pdf_y_pagina():
    respx.get(URL).mock(return_value=httpx.Response(200, json=FIXTURE))
    resultados = await buscar()
    quijote = resultados[0]
    assert quijote.titulo == "Don Quijote"
    assert quijote.autores == ["Cervantes Saavedra, Miguel de"]
    assert quijote.idioma == "es"
    assert quijote.pagina == "https://www.gutenberg.org/ebooks/2000"
    formatos = {a.formato: a.url for a in quijote.archivos}
    assert formatos["epub"] == "https://www.gutenberg.org/ebooks/2000.epub3.images"
    assert formatos["pdf"] == "https://www.gutenberg.org/files/2000/2000-pdf.pdf"
    assert all(a.fuente == "Project Gutenberg" for a in quijote.archivos)


@respx.mock
async def test_libro_sin_epub_ni_pdf_no_tiene_archivos():
    respx.get(URL).mock(return_value=httpx.Response(200, json=FIXTURE))
    assert (await buscar())[2].archivos == []


@respx.mock
async def test_respeta_limite():
    respx.get(URL).mock(return_value=httpx.Response(200, json=FIXTURE))
    assert len(await buscar(limite=1)) == 1


@respx.mock
async def test_error_http_lanza_ErrorFuente():
    respx.get(URL).mock(return_value=httpx.Response(500))
    with pytest.raises(ErrorFuente):
        await buscar()


@respx.mock
async def test_respuesta_con_forma_inesperada_lanza_ErrorFuente():
    respx.get(URL).mock(return_value=httpx.Response(200, json={"otra": "cosa"}))
    with pytest.raises(ErrorFuente):
        await buscar()


@respx.mock
async def test_consulta_con_caracteres_especiales_va_codificada():
    ruta = respx.get(URL).mock(return_value=httpx.Response(200, json=FIXTURE))
    consulta = 'cañón & "luz" #1'
    await buscar(consulta)
    assert ruta.calls.last.request.url.params["search"] == consulta
