from pathlib import Path

from buscador.config import cargar_config


def test_defaults_sin_archivo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = cargar_config()
    assert c.carpeta_descargas == Path.home() / "Libros" / "descargas"
    assert c.carpeta_convertidos == Path.home() / "Libros" / "convertidos"
    assert c.timeout == 8.0
    assert c.brave_clave is None
    assert "libgen" in c.dominios_excluidos


def test_lee_toml(tmp_path):
    ruta = tmp_path / "config.toml"
    ruta.write_text('timeout = 3\npuerto = 9000\n[brave]\nclave = "abc"\n[calibre]\nruta = "/x/ebook-convert"\n', encoding="utf-8")
    c = cargar_config(ruta)
    assert c.timeout == 3.0
    assert c.puerto == 9000
    assert c.brave_clave == "abc"
    assert c.calibre_ruta == "/x/ebook-convert"


def test_carpeta_con_tilde_se_expande(tmp_path):
    ruta = tmp_path / "config.toml"
    ruta.write_text('carpeta_descargas = "~/x"\n', encoding="utf-8")
    assert cargar_config(ruta).carpeta_descargas == Path.home() / "x"


def test_clave_vacia_cuenta_como_sin_clave(tmp_path):
    ruta = tmp_path / "config.toml"
    ruta.write_text('[brave]\nclave = ""\n', encoding="utf-8")
    assert cargar_config(ruta).brave_clave is None
