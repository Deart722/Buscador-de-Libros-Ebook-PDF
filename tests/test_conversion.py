import io
import shutil
import sys
import zipfile
from pathlib import Path

import pytest
from pypdf import PdfWriter

from buscador import conversion
from buscador.conversion import (
    ArchivoConDRM,
    CalibreNoEncontrado,
    ErrorConversion,
    PdfSinTexto,
    buscar_calibre,
    convertir,
)


def calibre_falso(carpeta: Path, codigo=0, error="") -> str:
    script = carpeta / "ebook-convert"
    script.write_text(
        f"#!{sys.executable}\n"
        "import shutil, sys\n"
        f"if {codigo}:\n"
        f"    sys.stderr.write({error!r})\n"
        f"    sys.exit({codigo})\n"
        "shutil.copy(sys.argv[1], sys.argv[2])\n"
    )
    script.chmod(0o755)
    return str(script)


def pdf_con_texto(ruta: Path) -> Path:
    contenido = b"BT /F1 18 Tf 20 100 Td (Hola mundo) Tj ET"
    objetos = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
        b"<</Length %d>>\nstream\n" % len(contenido) + contenido + b"\nendstream",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]
    salida, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, obj in enumerate(objetos, 1):
        offsets.append(len(salida))
        salida += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(salida)
    salida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    for o in offsets:
        salida += b"%010d 00000 n \n" % o
    salida += b"trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(objetos) + 1, xref)
    ruta.write_bytes(bytes(salida))
    return ruta


def epub(ruta: Path, algoritmo: str | None = None) -> Path:
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("OEBPS/c1.xhtml", "<html/>")
        if algoritmo:
            z.writestr(
                "META-INF/encryption.xml",
                f'<encryption><EncryptedData><EncryptionMethod Algorithm="{algoritmo}"/></EncryptedData></encryption>',
            )
    return ruta


def test_epub_a_pdf_crea_el_archivo_en_la_carpeta(tmp_path):
    origen = epub(tmp_path / "libro.epub")
    salida = convertir(origen, "pdf", tmp_path / "out", calibre_falso(tmp_path))
    assert salida == tmp_path / "out" / "libro.pdf" and salida.exists()


def test_pdf_con_texto_a_epub(tmp_path):
    origen = pdf_con_texto(tmp_path / "libro.pdf")
    salida = convertir(origen, "epub", tmp_path / "out", calibre_falso(tmp_path))
    assert salida.name == "libro.epub" and salida.exists()


def test_sin_calibre_lanza_CalibreNoEncontrado_con_enlace(tmp_path):
    with pytest.raises(CalibreNoEncontrado) as error:
        convertir(epub(tmp_path / "l.epub"), "pdf", tmp_path / "out", None)
    assert "https://calibre-ebook.com/download" in str(error.value)


def test_pdf_cifrado_se_rechaza_como_drm(tmp_path):
    escritor = PdfWriter()
    escritor.add_blank_page(100, 100)
    escritor.encrypt("secreto")
    ruta = tmp_path / "cifrado.pdf"
    with ruta.open("wb") as f:
        escritor.write(f)
    with pytest.raises(ArchivoConDRM):
        convertir(ruta, "epub", tmp_path / "out", calibre_falso(tmp_path))


def test_epub_con_encryption_xml_de_drm_se_rechaza(tmp_path):
    origen = epub(tmp_path / "drm.epub", "http://www.w3.org/2001/04/xmlenc#aes128-cbc")
    with pytest.raises(ArchivoConDRM):
        convertir(origen, "pdf", tmp_path / "out", calibre_falso(tmp_path))


def test_epub_con_solo_ofuscacion_de_fuentes_es_valido(tmp_path):
    origen = epub(tmp_path / "fuentes.epub", "http://www.idpf.org/2008/embedding")
    assert convertir(origen, "pdf", tmp_path / "out", calibre_falso(tmp_path)).exists()


def test_pdf_sin_texto_lanza_PdfSinTexto(tmp_path):
    escritor = PdfWriter()
    escritor.add_blank_page(100, 100)
    ruta = tmp_path / "escaneado.pdf"
    with ruta.open("wb") as f:
        escritor.write(f)
    with pytest.raises(PdfSinTexto):
        convertir(ruta, "epub", tmp_path / "out", calibre_falso(tmp_path))


def test_destino_igual_al_origen_lanza_ErrorConversion(tmp_path):
    with pytest.raises(ErrorConversion):
        convertir(epub(tmp_path / "l.epub"), "epub", tmp_path / "out", calibre_falso(tmp_path))


def test_fallo_de_calibre_lanza_ErrorConversion_con_su_ultima_linea(tmp_path):
    calibre = calibre_falso(tmp_path, codigo=1, error="aviso\nNo se pudo leer la portada\n")
    with pytest.raises(ErrorConversion) as error:
        convertir(epub(tmp_path / "l.epub"), "pdf", tmp_path / "out", calibre)
    assert "No se pudo leer la portada" in str(error.value)


def test_buscar_calibre_prefiere_la_ruta_de_config(tmp_path, monkeypatch):
    mio = tmp_path / "mi-ebook-convert"
    mio.write_text("x")
    monkeypatch.setattr(shutil, "which", lambda nombre: "/usr/bin/ebook-convert")
    assert buscar_calibre(str(mio)) == str(mio)
    assert buscar_calibre(None) == "/usr/bin/ebook-convert"


def test_buscar_calibre_devuelve_None_si_no_hay(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda nombre: None)
    monkeypatch.setattr(conversion, "RUTAS_WINDOWS", [])
    assert buscar_calibre("/no/existe") is None
