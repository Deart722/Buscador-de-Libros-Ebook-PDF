import io
import zipfile

import httpx
import pytest
import respx

from buscador.descargas import ErrorDescarga, descargar, nombre_seguro

URL = "https://ejemplo.org/libro"
PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF"


def epub_bytes(mimetype=b"application/epub+zip"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", mimetype)
        z.writestr("OEBPS/c1.xhtml", "<html/>")
    return buf.getvalue()


async def bajar(tmp_path, url=URL, formato="pdf", nombre="A - Libro.pdf"):
    async with httpx.AsyncClient() as cliente:
        return await descargar(url, formato, nombre, tmp_path, cliente)


def test_nombre_seguro_quita_caracteres_de_windows():
    nombre = nombre_seguro(["A"], 'Qué: ¿cómo? "x" * / \\ | <b>', "pdf")
    assert not set('<>:"/\\|?*') & set(nombre)
    assert nombre.endswith(".pdf") and nombre.startswith("A - ")


def test_nombre_seguro_evita_nombres_reservados():
    for reservado in ("CON", "nul", "COM1"):
        assert nombre_seguro([], reservado, "pdf").split(".")[0].upper() != reservado.upper()


def test_nombre_seguro_no_termina_en_punto_ni_espacio_antes_de_la_extension():
    base = nombre_seguro(["A"], "Fin con puntos... ", "epub")[: -len(".epub")]
    assert not base.endswith((".", " "))


def test_nombre_seguro_limita_longitud_y_conserva_extension():
    nombre = nombre_seguro(["Autor " * 30], "Título " * 100, "pdf")
    assert len(nombre) <= 150 and nombre.endswith(".pdf")


def test_nombre_seguro_sin_titulo_usa_uno_por_defecto():
    assert nombre_seguro([], "???", "epub") == "libro.epub"


@respx.mock
async def test_descarga_pdf_valido(tmp_path):
    respx.get(URL).mock(return_value=httpx.Response(200, content=PDF))
    ruta = await bajar(tmp_path)
    assert ruta == tmp_path / "A - Libro.pdf" and ruta.read_bytes() == PDF
    assert list(tmp_path.glob("*.part")) == []


@respx.mock
async def test_descarga_epub_valido(tmp_path):
    respx.get(URL).mock(return_value=httpx.Response(200, content=epub_bytes()))
    ruta = await bajar(tmp_path, formato="epub", nombre="A - Libro.epub")
    assert ruta.exists()


@respx.mock
async def test_html_disfrazado_de_pdf_se_rechaza_y_no_deja_archivos(tmp_path):
    respx.get(URL).mock(return_value=httpx.Response(200, content=b"<html><body>Error 403</body></html>"))
    with pytest.raises(ErrorDescarga):
        await bajar(tmp_path)
    assert list(tmp_path.iterdir()) == []


@respx.mock
async def test_zip_que_no_es_epub_se_rechaza(tmp_path):
    respx.get(URL).mock(return_value=httpx.Response(200, content=epub_bytes(b"otra cosa")))
    with pytest.raises(ErrorDescarga):
        await bajar(tmp_path, formato="epub", nombre="A - Libro.epub")
    assert list(tmp_path.iterdir()) == []


@respx.mock(assert_all_called=False)
async def test_no_descarga_dos_veces(tmp_path):
    ruta_mock = respx.get(URL).mock(return_value=httpx.Response(200, content=PDF))
    (tmp_path / "A - Libro.pdf").write_bytes(PDF)
    await bajar(tmp_path)
    assert ruta_mock.call_count == 0


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://x/libro.pdf", "javascript:alert(1)", "/ruta/local.pdf"])
async def test_rechaza_esquemas_no_http(tmp_path, url):
    with pytest.raises(ErrorDescarga):
        await bajar(tmp_path, url=url)


async def test_rechaza_nombre_con_ruta(tmp_path):
    with pytest.raises(ErrorDescarga):
        await bajar(tmp_path, nombre="../fuera.pdf")


@respx.mock
async def test_error_http_lanza_ErrorDescarga(tmp_path):
    respx.get(URL).mock(return_value=httpx.Response(404))
    with pytest.raises(ErrorDescarga):
        await bajar(tmp_path)
    assert list(tmp_path.iterdir()) == []
