import io
import json
import sys
import zipfile
from pathlib import Path

import httpx
import respx
from fastapi.testclient import TestClient

from buscador.app import crear_app
from buscador.config import Config
from buscador.models import Archivo, ErrorFuente, Resultado

BASE = "http://127.0.0.1:8000"
BRAVE = "https://api.search.brave.com/res/v1/web/search"
FIXTURE_BRAVE = json.loads((Path(__file__).parent / "fixtures" / "brave.json").read_text(encoding="utf-8"))


class Falsa:
    def __init__(self, nombre, resultados=(), error=None):
        self.nombre, self.resultados, self.error, self.llamadas = nombre, list(resultados), error, 0

    async def buscar(self, consulta, cliente, limite):
        self.llamadas += 1
        if self.error:
            raise self.error
        return self.resultados


def libro(titulo="Don Quijote", autor="Miguel de Cervantes", fuente="A", url="https://x/q.epub"):
    return Resultado(titulo, [autor], fuente, "https://x/q", [Archivo("epub", url, fuente)], idioma="es")


def calibre_falso(carpeta: Path) -> str:
    script = carpeta / "ebook-convert"
    script.write_text(f"#!{sys.executable}\nimport shutil, sys\nshutil.copy(sys.argv[1], sys.argv[2])\n")
    script.chmod(0o755)
    return str(script)


def config(tmp_path, **extra) -> Config:
    return Config(
        carpeta_descargas=tmp_path / "descargas",
        carpeta_convertidos=tmp_path / "convertidos",
        calibre_ruta=extra.pop("calibre_ruta", calibre_falso(tmp_path)),
        **extra,
    )


def abrir(tmp_path, fuentes=None, **extra):
    return TestClient(crear_app(config(tmp_path, **extra), fuentes), base_url=BASE)


def epub_bytes():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
    return buf.getvalue()


def test_buscar_vacio_devuelve_400(tmp_path):
    f = Falsa("A", [libro()])
    with abrir(tmp_path, [f]) as c:
        for q in ("", "   "):
            r = c.get("/api/buscar", params={"q": q})
            assert r.status_code == 400 and r.json()["detail"] == "Escribe algo para buscar"
        assert c.get("/api/buscar").status_code == 400
    assert f.llamadas == 0


def test_buscar_devuelve_grupos_y_enlaces_externos(tmp_path):
    with abrir(tmp_path, [Falsa("A", [libro()])]) as c:
        datos = c.get("/api/buscar", params={"q": "quijote"}).json()
    assert datos["grupos"][0]["titulo"] == "Don Quijote"
    assert datos["grupos"][0]["archivos"][0]["formato"] == "epub"
    assert datos["avisos"] == []
    assert len(datos["enlaces_externos"]) == 3


def test_filtra_por_formato_e_idioma_y_por_fuentes(tmp_path):
    a, b = Falsa("A", [libro()]), Falsa("B", [libro("Otro", "Ana Pérez", "B")])
    with abrir(tmp_path, [a, b]) as c:
        solo_a = c.get("/api/buscar", params={"q": "x", "fuentes": "A"}).json()
        pdf = c.get("/api/buscar", params={"q": "x", "formato": "pdf"}).json()
        invalido = c.get("/api/buscar", params={"q": "x", "formato": "mobi"})
    assert [g["titulo"] for g in solo_a["grupos"]] == ["Don Quijote"] and b.llamadas == 1
    assert pdf["grupos"] == []
    assert invalido.status_code == 422


def test_todas_las_fuentes_fallan_responde_200_con_avisos(tmp_path):
    fuentes = [Falsa(n, error=ErrorFuente("x")) for n in ("A", "B")]
    with abrir(tmp_path, fuentes) as c:
        r = c.get("/api/buscar", params={"q": "quijote"})
    assert r.status_code == 200
    assert r.json()["grupos"] == [] and r.json()["avisos"] == ["A no respondió", "B no respondió"]


def test_buscar_web_sin_clave_da_400(tmp_path):
    with abrir(tmp_path, [Falsa("A")]) as c:
        r = c.get("/api/buscar", params={"q": "x", "web": 1})
    assert r.status_code == 400 and "Brave" in r.json()["detail"]


@respx.mock
def test_buscar_web_con_clave_agrega_resultados_sin_verificar(tmp_path):
    respx.get(BRAVE).mock(return_value=httpx.Response(200, json=FIXTURE_BRAVE))
    with abrir(tmp_path, [Falsa("A")], brave_clave="K") as c:
        datos = c.get("/api/buscar", params={"q": "x", "web": 1}).json()
    assert datos["grupos"] and all(g["verificado"] is False for g in datos["grupos"])


def test_host_ajeno_da_403(tmp_path):
    with abrir(tmp_path, [Falsa("A")]) as c:
        assert c.get("/api/estado", headers={"Host": "malo.example"}).status_code == 403
        assert c.get("/api/estado", headers={"Host": "127.0.0.1:9999"}).status_code == 403


def test_origin_ajeno_da_403_tambien_en_post(tmp_path):
    with abrir(tmp_path, [Falsa("A")]) as c:
        malo = {"Origin": "https://malo.example"}
        assert c.get("/api/estado", headers=malo).status_code == 403
        r = c.post("/api/descargar", headers=malo, json={"url": "https://x/a.pdf", "formato": "pdf", "titulo": "t"})
        assert r.status_code == 403
        assert c.get("/api/estado", headers={"Origin": BASE}).status_code == 200
        assert c.get("/api/estado", headers={"Origin": "http://localhost:8000", "Host": "localhost:8000"}).status_code == 200


@respx.mock
def test_descargar_y_convertir_flujo_feliz(tmp_path):
    respx.get("https://x/q.epub").mock(return_value=httpx.Response(200, content=epub_bytes()))
    with abrir(tmp_path, [Falsa("A")]) as c:
        d = c.post("/api/descargar", json={"url": "https://x/q.epub", "formato": "epub",
                                           "titulo": "Don Quijote", "autores": ["Miguel de Cervantes"]})
        assert d.status_code == 200
        ruta = Path(d.json()["ruta"])
        assert ruta == tmp_path / "descargas" / "Miguel de Cervantes - Don Quijote.epub" and ruta.exists()
        k = c.post("/api/convertir", json={"ruta": str(ruta), "destino": "pdf"})
        assert k.status_code == 200
        assert Path(k.json()["ruta"]) == tmp_path / "convertidos" / "Miguel de Cervantes - Don Quijote.pdf"
        assert k.json()["aviso"] is None


@respx.mock
def test_descarga_invalida_da_422_con_mensaje(tmp_path):
    respx.get("https://x/a.pdf").mock(return_value=httpx.Response(200, content=b"<html>error</html>"))
    with abrir(tmp_path, [Falsa("A")]) as c:
        r = c.post("/api/descargar", json={"url": "https://x/a.pdf", "formato": "pdf", "titulo": "t"})
    assert r.status_code == 422 and "PDF válido" in r.json()["detail"]


def test_convertir_ruta_fuera_de_descargas_da_400(tmp_path):
    with abrir(tmp_path, [Falsa("A")]) as c:
        fuera = tmp_path / "otro.epub"
        fuera.write_bytes(epub_bytes())
        traversal = tmp_path / "descargas" / ".." / ".." / "etc" / "passwd"
        for ruta in (fuera, traversal):
            r = c.post("/api/convertir", json={"ruta": str(ruta), "destino": "pdf"})
            assert r.status_code == 400


def test_convertir_sin_calibre_da_422_con_enlace(tmp_path, monkeypatch):
    monkeypatch.setattr("buscador.app.buscar_calibre", lambda ruta: None)
    cfg = config(tmp_path)
    cfg.carpeta_descargas.mkdir()
    (cfg.carpeta_descargas / "l.epub").write_bytes(epub_bytes())
    with TestClient(crear_app(cfg, [Falsa("A")]), base_url=BASE) as c:
        r = c.post("/api/convertir", json={"ruta": str(cfg.carpeta_descargas / "l.epub"), "destino": "pdf"})
    assert r.status_code == 422 and "calibre-ebook.com" in r.json()["detail"]


def test_estado_refleja_calibre_y_clave_de_brave(tmp_path):
    with abrir(tmp_path, [Falsa("A"), Falsa("B")], brave_clave="K") as c:
        datos = c.get("/api/estado").json()
    assert datos == {"calibre": True, "web": True, "fuentes": ["A", "B"]}


def test_raiz_sirve_el_html(tmp_path):
    with abrir(tmp_path, [Falsa("A")]) as c:
        r = c.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "<title>Buscador de libros EPUB y PDF</title>" in r.text


def test_main_escucha_solo_en_localhost(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    from buscador import __main__ as principal

    captura = {}
    monkeypatch.setattr(principal.uvicorn, "run", lambda app, **kw: captura.update(kw))
    principal.main()
    assert captura["host"] == "127.0.0.1" and captura["port"] == 8000
