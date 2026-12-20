from buscador.models import Archivo, Resultado
from buscador.normalizar import fusionar, normalizar, ordenar


def res(titulo, autores, fuente="A", isbn=None, verificado=True, archivos=None, pagina=None):
    return Resultado(
        titulo=titulo,
        autores=autores,
        fuente=fuente,
        pagina=pagina,
        archivos=archivos or [],
        isbn=isbn,
        verificado=verificado,
    )


def test_normalizar_quita_tildes_mayusculas_y_signos():
    assert normalizar("  ¡El Quijote: Ñandú! ") == "el quijote nandu"


def test_fusiona_mismo_isbn():
    grupos = fusionar([
        res("Don Quijote", ["X"], isbn="9781234567897"),
        res("El ingenioso hidalgo", ["Y"], fuente="B", isbn="9781234567897"),
    ])
    assert len(grupos) == 1


def test_fusiona_autor_en_distinto_orden():
    a = Archivo("epub", "https://a/1.epub", "Gutenberg")
    b = Archivo("pdf", "https://b/1.pdf", "IA")
    grupos = fusionar([
        res("Don Quijote", ["Cervantes Saavedra, Miguel de"], fuente="Gutenberg", archivos=[a], pagina="https://a"),
        res("Don Quijote", ["Miguel de Cervantes"], fuente="IA", archivos=[b], pagina="https://b"),
    ])
    assert len(grupos) == 1
    assert grupos[0].fuentes == ["Gutenberg", "IA"]
    assert grupos[0].archivos == [a, b]
    assert grupos[0].paginas == {"Gutenberg": "https://a", "IA": "https://b"}


def test_no_fusiona_autores_distintos():
    grupos = fusionar([res("Poemas", ["Ana Pérez"]), res("Poemas", ["Luis Gómez"], fuente="B")])
    assert len(grupos) == 2


def test_grupo_con_un_resultado_sin_verificar_es_no_verificado():
    solo_web = fusionar([res("Libro", ["Ana Pérez"], verificado=False)])
    mixto = fusionar([
        res("Libro", ["Ana Pérez"], verificado=False),
        res("Libro", ["Ana Pérez"], fuente="B", verificado=True),
    ])
    assert solo_web[0].verificado is False
    assert mixto[0].verificado is True


def test_ordenar_prioriza_titulo_y_autor():
    grupos = fusionar([res("Cocina fácil", ["Ana Pérez"]), res("Veinte mil leguas", ["Julio Verne"], fuente="B")])
    ordenados = ordenar(grupos, "verne")
    assert ordenados[0].autores == ["Julio Verne"]


def test_normalizar_conserva_escrituras_no_latinas():
    assert normalizar("战争与和平") == "战争与和平"
    assert normalizar("Война и мир!") != ""


def test_no_fusiona_libros_distintos_con_titulos_no_latinos():
    grupos = fusionar([res("战争与和平", []), res("红楼梦", [], fuente="B")])
    assert len(grupos) == 2
