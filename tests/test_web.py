import json
from pathlib import Path

import httpx
import pytest
import respx

from buscador.config import DOMINIOS_EXCLUIDOS
from buscador.fuentes.base import USER_AGENT, crear_cliente
from buscador.models import ErrorFuente
from buscador.web import BuscadorWeb

BRAVE = "https://api.search.brave.com/res/v1/web/search"
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "brave.json").read_text(encoding="utf-8"))


async def buscar(consulta="x", limite=10, clave="K123"):
    async with crear_cliente() as cliente:
        return await BuscadorWeb(clave, DOMINIOS_EXCLUIDOS).buscar(consulta, cliente, limite)


@respx.mock
async def test_resultados_marcados_sin_verificar():
    respx.get(BRAVE).mock(return_value=httpx.Response(200, json=FIXTURE))
    resultados = await buscar()
    assert resultados and all(not r.verificado for r in resultados)
    assert {r.fuente for r in resultados} == {"Web (sin verificar)"}


@respx.mock
async def test_url_directa_genera_archivo_y_otra_solo_pagina():
    respx.get(BRAVE).mock(return_value=httpx.Response(200, json=FIXTURE))
    por_titulo = {r.titulo: r for r in await buscar()}
    assert [a.formato for a in por_titulo["Libro X (PDF)"].archivos] == ["pdf"]
    assert por_titulo["Libro X (PDF)"].archivos[0].url == "https://universidad.example.edu/libros/x.pdf"
    assert [a.formato for a in por_titulo["Epub directo"].archivos] == ["epub"]
    blog = por_titulo["Página sobre X"]
    assert blog.archivos == [] and blog.pagina == "https://blog.example.com/x"


@respx.mock
async def test_excluye_dominios_de_bibliotecas_sombra():
    respx.get(BRAVE).mock(return_value=httpx.Response(200, json=FIXTURE))
    assert not any("libgen" in (r.pagina or "") for r in await buscar())


@respx.mock
async def test_hace_una_consulta_por_formato_sin_duplicar_resultados():
    ruta = respx.get(BRAVE).mock(return_value=httpx.Response(200, json=FIXTURE))
    resultados = await buscar('cañón & "luz" #1')
    consultas = {c.request.url.params["q"] for c in ruta.calls}
    assert consultas == {'cañón & "luz" #1 filetype:epub', 'cañón & "luz" #1 filetype:pdf'}
    urls = [r.pagina for r in resultados]
    assert len(urls) == len(set(urls))


@respx.mock
async def test_envia_token_y_user_agent_generico():
    ruta = respx.get(BRAVE).mock(return_value=httpx.Response(200, json=FIXTURE))
    await buscar()
    cabeceras = ruta.calls.last.request.headers
    assert cabeceras["x-subscription-token"] == "K123"
    assert cabeceras["user-agent"] == USER_AGENT == "buscador-libros/0.1"


@respx.mock
async def test_error_http_lanza_ErrorFuente():
    respx.get(BRAVE).mock(return_value=httpx.Response(401))
    with pytest.raises(ErrorFuente):
        await buscar()
