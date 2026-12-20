import re

from fastapi.testclient import TestClient

from buscador.app import crear_app
from buscador.config import Config

BASE = "http://127.0.0.1:8000"


def cliente(tmp_path):
    cfg = Config(carpeta_descargas=tmp_path / "d", carpeta_convertidos=tmp_path / "c")
    app = crear_app(cfg, [])
    return TestClient(app, base_url=BASE), app


def test_html_tiene_titulo_y_controles(tmp_path):
    c, _ = cliente(tmp_path)
    with c:
        html = c.get("/").text
    assert "<title>Buscador de libros EPUB y PDF</title>" in html
    for id_ in ("q", "web", "resultados", "estado", "ejemplos", "avisos", "fuentes", "idioma"):
        assert f'id="{id_}"' in html
    assert "/static/estilos.css" in html and "/static/app.js" in html


def test_css_define_tokens_y_modo_oscuro(tmp_path):
    c, _ = cliente(tmp_path)
    with c:
        css = c.get("/static/estilos.css").text
    for texto in ("--acento", "--papel", "--tinta", "prefers-color-scheme: dark", '[data-theme="dark"]', "color-scheme: dark", "prefers-reduced-motion", ":focus-visible"):
        assert texto in css
    assert re.search(r"body\s*\{[^}]*background", css)


def test_js_usa_solo_rutas_de_la_api_que_existen(tmp_path):
    c, app = cliente(tmp_path)
    with c:
        js = c.get("/static/app.js").text
    usadas = set(re.findall(r'"(/api/[a-z]+)', js))
    existentes = {r.path for r in app.routes}
    assert usadas and usadas <= existentes


def test_js_no_inserta_datos_de_las_fuentes_como_html(tmp_path):
    c, _ = cliente(tmp_path)
    with c:
        respuesta = c.get("/static/app.js")
    assert respuesta.status_code == 200 and len(respuesta.text) > 500
    js = respuesta.text
    for peligroso in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert peligroso not in js


def test_js_agrega_hijos_solo_con_el_ayudante(tmp_path):
    """`append` nativo escribe "null" o "[object HTMLElement]" si recibe null o una lista."""
    c, _ = cliente(tmp_path)
    with c:
        js = c.get("/static/app.js").text
    sueltos = [l.strip() for l in js.splitlines() if ".append(" in l and "hijo" not in l]
    assert sueltos == []


def test_js_aplana_listas_anidadas_de_hijos(tmp_path):
    """Las insignias y los enlaces llegan como listas dentro de listas: hay que aplanar todo."""
    c, _ = cliente(tmp_path)
    with c:
        js = c.get("/static/app.js").text
    assert "hijos.flat(Infinity)" in js


def test_js_valida_el_esquema_de_los_enlaces(tmp_path):
    c, _ = cliente(tmp_path)
    with c:
        js = c.get("/static/app.js").text
    assert "urlSegura" in js and js.count("urlSegura(") >= 3
