# Buscador de Libros EPUB y PDF — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Una aplicación web local que busca libros EPUB/PDF en varias bibliotecas abiertas (y, opcionalmente, en la web), los descarga y convierte entre EPUB y PDF.

**Architecture:** Paquete Python `buscador`. Cada fuente es un módulo con la misma interfaz (`Fuente`) que devuelve `Resultado`s; un orquestador las consulta en paralelo con tiempo máximo, fusiona duplicados y devuelve `Grupo`s. FastAPI sirve la API JSON y una página estática. La conversión llama a `ebook-convert` de Calibre.

**Tech Stack:** Python 3.11+, FastAPI, uvicorn, httpx (async), pypdf, pytest, pytest-asyncio, respx. Interfaz en HTML/CSS/JS sin framework.

**Spec:** `docs/superpowers/specs/2026-12-20-buscador-libros-design.md`

## Global Constraints

- Python 3.11 o superior; servidor FastAPI; cliente HTTP httpx asíncrono; `python -m buscador` arranca la app.
- El servidor escucha solo en `127.0.0.1` (puerto 8000 por defecto, configurable). El host no es configurable.
- Carpetas por defecto: `~/Libros/descargas` y `~/Libros/convertidos` (`Path.home()`, funciona en Windows).
- Tiempo máximo por fuente: 8 s por defecto. Una fuente caída o lenta nunca bloquea la búsqueda: se muestra "<Fuente> no respondió" y el resto sigue.
- Configuración en `config.toml` (carpetas, tiempo máximo, clave de Brave, clave opcional de Google Books, ruta de Calibre).
- Las peticiones salientes usan el `User-Agent` genérico `buscador-libros/0.1`, sin datos personales.
- Solo EPUB ↔ PDF. Sin OCR. Sin quitar DRM (se informa y se detiene).
- La opción B (web) está apagada por defecto, exige clave propia de Brave y marca todo como "Sin verificar". Excluye dominios de bibliotecas "sombra".
- Nunca se apunta a sitios de descarga pirata.
- Las pruebas son offline (respx); las respuestas de ejemplo se escriben a mano con la forma documentada de cada API. Las pruebas en vivo las hace la persona con `scripts/verificar_fuentes.py`.
- Se trabaja y se sube directamente a `main` (sin pull request). Cada commit termina con las líneas de atribución de la sesión.
- Textos de la interfaz y mensajes de error en español.

## Review Focus

1. Consulta vacía o solo espacios: no se consulta ninguna fuente; la API responde 400 con "Escribe algo para buscar".
2. Consulta con `ñ`, tildes, comillas, `&` y `#`: llega bien codificada a cada fuente (nunca pegada a mano en la URL).
3. Título con caracteres que Windows no admite (`: ? " * / \`), nombres reservados (`CON`) o muy largo: el archivo se guarda con un nombre válido y corto.
4. Un "PDF" que en realidad es una página HTML de error: se rechaza y no queda ningún archivo en disco.
5. Petición a la API desde una página web ajena (cabecera `Origin` o `Host` que no es local): responde 403.

Cada línea tiene su prueba en la tarea que se indica en su paso de pruebas (tareas 4, 6, 7, 9 y 11).

---

## Estructura de archivos

```
pyproject.toml · config.example.toml · .gitignore · README.md
.github/workflows/ci.yml
src/buscador/{__init__,__main__,models,normalizar,config,busqueda,web,descargas,conversion,app}.py
src/buscador/fuentes/{__init__,base,gutenberg,internet_archive,open_library,google_books,oapen_doab,wikisource}.py
src/buscador/static/{index.html,estilos.css,app.js}
scripts/verificar_fuentes.py
tests/ (un archivo por módulo) · tests/fixtures/*.json
```

---

### Task 1: Entorno del proyecto

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `config.example.toml`, `.github/workflows/ci.yml`, `src/buscador/__init__.py`, `tests/test_humo.py`
- Modify: `README.md` (título bilingüe y una línea de descripción)

**Interfaces:**
- Produces: paquete instalable `buscador` con `__version__ = "0.1.0"`; extra `dev` con pytest, pytest-asyncio (modo `auto`), respx. Dependencias: fastapi, uvicorn, httpx, pypdf. Los archivos de `static/` se incluyen como datos del paquete.

- [ ] **Step 1: Escribir la prueba** `tests/test_humo.py::test_version` → `import buscador; assert buscador.__version__ == "0.1.0"`.
- [ ] **Step 2:** Ejecutar `pytest tests/test_humo.py -v`. Esperado: FAIL (módulo no existe).
- [ ] **Step 3:** Crear `pyproject.toml` (setuptools, layout `src/`, `requires-python = ">=3.11"`, `[tool.pytest.ini_options] asyncio_mode = "auto"`), `.gitignore` (Python, `.venv`, `config.toml`, `Libros/`), `config.example.toml` con todas las claves de la tarea 2 comentadas, y `ci.yml` (Python 3.11 y 3.13, `pip install -e ".[dev]"`, `pytest`). README: título "Buscador de Libros EPUB y PDF (Ebook Search)".
- [ ] **Step 4:** `pip install -e ".[dev]" && pytest -v`. Esperado: PASS.
- [ ] **Step 5: Commit** `git add -A && git commit -m "entorno del proyecto, CI y diseño"` y `git push origin main`.

### Task 2: Modelos, normalización y fusión

**Files:**
- Create: `src/buscador/models.py`, `src/buscador/normalizar.py`
- Test: `tests/test_normalizar.py`

**Interfaces:**
- Produces (`models.py`):
  - `Archivo(formato: Literal["epub","pdf"], url: str, fuente: str, tamano: int | None = None)` — dataclass congelada.
  - `Resultado(titulo: str, autores: list[str], fuente: str, pagina: str | None, archivos: list[Archivo], idioma: str | None = None, anio: int | None = None, isbn: str | None = None, verificado: bool = True)`.
  - `Grupo(titulo, autores, idioma, anio, isbn, fuentes: list[str], paginas: dict[str, str], archivos: list[Archivo], verificado: bool)`.
  - `class ErrorFuente(Exception)`.
- Produces (`normalizar.py`): `normalizar(texto: str) -> str`; `fusionar(resultados: list[Resultado]) -> list[Grupo]`; `ordenar(grupos: list[Grupo], consulta: str) -> list[Grupo]`.

- [ ] **Step 1: Pruebas:**
  - `test_normalizar_quita_tildes_mayusculas_y_signos`: `normalizar("  ¡El Quijote: Ñandú! ") == "el quijote nandu"`.
  - `test_fusiona_mismo_isbn`: dos resultados con título distinto e igual ISBN → 1 grupo.
  - `test_fusiona_autor_en_distinto_orden`: autores `"Cervantes Saavedra, Miguel de"` y `"Miguel de Cervantes"` con el mismo título → 1 grupo con las dos fuentes y los archivos de ambos.
  - `test_no_fusiona_autores_distintos`: mismo título, autores `"Ana Pérez"` y `"Luis Gómez"` → 2 grupos.
  - `test_grupo_con_un_resultado_sin_verificar_es_no_verificado`: `verificado` es `False` solo si todos sus resultados son no verificados.
  - `test_ordenar_prioriza_titulo_y_autor`: con consulta `"verne"`, el grupo con ese autor va antes que uno que no lo tiene.
- [ ] **Step 2:** `pytest tests/test_normalizar.py -v`. Esperado: FAIL.
- [ ] **Step 3:** Implementar. Clave de fusión: ISBN si lo hay; si no, título normalizado igual y conjuntos de palabras del primer autor con uno contenido en el otro (mínimo 2 palabras). Un autor en forma "Apellido, Nombre" se reordena antes de comparar. `ordenar`: puntúa 2 por cada palabra de la consulta en el título y 1 por cada una en los autores; desempata por más fuentes.
- [ ] **Step 4:** Pruebas en verde.
- [ ] **Step 5: Commit** `modelos y fusión de resultados`.

### Task 3: Configuración

**Files:**
- Create: `src/buscador/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces: `Config` (dataclass): `carpeta_descargas: Path`, `carpeta_convertidos: Path`, `timeout: float = 8.0`, `max_por_fuente: int = 10`, `puerto: int = 8000`, `brave_clave: str | None`, `google_books_clave: str | None`, `calibre_ruta: str | None`, `wikisource_idiomas: list[str] = ["es","en"]`, `dominios_excluidos: list[str]` (por defecto: `libgen`, `z-lib`, `zlibrary`, `1lib`, `b-ok`, `annas-archive`, `sci-hub`, `pdfdrive`, `oceanofpdf`). `cargar_config(ruta: Path | None = None) -> Config`: sin archivo devuelve los valores por defecto; busca `config.toml` en el directorio actual si `ruta` es `None`.

- [ ] **Step 1: Pruebas:** `test_defaults_sin_archivo` (descargas == `Path.home()/"Libros"/"descargas"`, timeout 8.0, brave_clave `None`); `test_lee_toml` (un `config.toml` en `tmp_path` con `timeout = 3` y `[brave] clave = "abc"` → `timeout == 3.0` y `brave_clave == "abc"`); `test_carpeta_con_tilde_se_expande` (`"~/x"` → `Path.home()/"x"`).
- [ ] **Step 2:** `pytest tests/test_config.py -v`. FAIL.
- [ ] **Step 3:** Implementar con `tomllib`. Estructura del TOML: claves planas para carpetas/timeout/puerto y tablas `[brave]`, `[google_books]`, `[calibre]` (`ruta`).
- [ ] **Step 4:** Verde.
- [ ] **Step 5: Commit** `configuración`.

### Task 4: Fuente base y Project Gutenberg

**Files:**
- Create: `src/buscador/fuentes/__init__.py`, `src/buscador/fuentes/base.py`, `src/buscador/fuentes/gutenberg.py`, `tests/fixtures/gutenberg.json`
- Test: `tests/test_fuente_gutenberg.py`

**Interfaces:**
- Consumes: `Resultado`, `Archivo`, `ErrorFuente` (tarea 2).
- Produces (`base.py`): `class Fuente(Protocol)` con `nombre: str` y `async def buscar(self, consulta: str, cliente: httpx.AsyncClient, limite: int) -> list[Resultado]`. Todas las fuentes lanzan `ErrorFuente` si la respuesta es un error HTTP o no tiene la forma esperada.
- Produces (`gutenberg.py`): `class Gutenberg` con `nombre = "Project Gutenberg"`, consulta `https://gutendex.com/books/` con `params={"search": consulta}`.
- Produces (`fuentes/__init__.py`): `construir_fuentes(config: Config) -> list[Fuente]` (se completa en las tareas 5–7; aquí devuelve `[Gutenberg()]`).

- [ ] **Step 1: Pruebas** (con `respx`, fixture escrito a mano con la forma de Gutendex: `results[].title`, `authors[].name`, `languages`, `formats` con `application/epub+zip` y a veces `application/pdf`):
  - `test_devuelve_epub_y_pagina`: el resultado trae un `Archivo` epub con la URL del fixture y `pagina == "https://www.gutenberg.org/ebooks/<id>"`.
  - `test_respeta_limite`: con `limite=1` devuelve 1 resultado.
  - `test_error_http_lanza_ErrorFuente`: respuesta 500 → `pytest.raises(ErrorFuente)`.
  - `test_consulta_con_caracteres_especiales_va_codificada` (**Review Focus 2**): se busca `'cañón & "luz" #1'` y la petición capturada por respx tiene `request.url.params["search"] == 'cañón & "luz" #1'`.
- [ ] **Step 2:** `pytest tests/test_fuente_gutenberg.py -v`. FAIL.
- [ ] **Step 3:** Implementar `Gutenberg.buscar`. Autores en el orden de la fuente; `idioma` = primer código de `languages`.
- [ ] **Step 4:** Verde.
- [ ] **Step 5: Commit** `fuente Project Gutenberg`.

### Task 5: Internet Archive y Open Library

**Files:**
- Create: `src/buscador/fuentes/internet_archive.py`, `src/buscador/fuentes/open_library.py`, `tests/fixtures/ia_search.json`, `tests/fixtures/ia_metadata.json`, `tests/fixtures/open_library.json`
- Test: `tests/test_fuente_ia_ol.py`
- Modify: `src/buscador/fuentes/__init__.py` (añadir ambas)

**Interfaces:**
- Consumes: `Fuente`, `Resultado`, `Archivo`, `ErrorFuente`.
- Produces: `class InternetArchive` (`nombre = "Internet Archive"`): busca en `https://archive.org/advancedsearch.php` con `q = f"({consulta}) AND mediatype:texts AND -access-restricted-item:true"`, `output=json`, `rows=limite`; para cada documento consulta `https://archive.org/metadata/<identifier>` y crea `Archivo`s para los ficheros de formato `EPUB` y `Text PDF`/`Additional Text PDF`, con URL `https://archive.org/download/<identifier>/<nombre>`; `pagina = https://archive.org/details/<identifier>`. Las consultas de metadatos van en paralelo y un fallo en una sola se ignora (ese resultado queda sin archivos).
- Produces: `class OpenLibrary` (`nombre = "Open Library"`): `https://openlibrary.org/search.json` con `q` y `fields=title,author_name,first_publish_year,language,isbn,ia`; no devuelve archivos, solo `pagina = https://archive.org/details/<ia[0]>` y el ISBN (sirve para fusionar con Internet Archive).

- [ ] **Step 1: Pruebas:** `test_ia_extrae_epub_y_pdf` (solo se crean archivos para los formatos pedidos; el tamaño sale de `size`); `test_ia_ignora_fallo_de_metadatos` (un metadata con 500 → ese resultado sin archivos, los demás intactos); `test_ia_excluye_prestamo_en_la_consulta` (la `q` capturada contiene `-access-restricted-item:true`); `test_open_library_devuelve_isbn_y_pagina`; `test_open_library_error_lanza_ErrorFuente`.
- [ ] **Step 2:** `pytest tests/test_fuente_ia_ol.py -v`. FAIL.
- [ ] **Step 3:** Implementar ambas clases. `anio` de `year`/`first_publish_year`; `isbn` = primer ISBN-13 si existe.
- [ ] **Step 4:** Verde.
- [ ] **Step 5: Commit** `fuentes Internet Archive y Open Library`.

### Task 6: Google Books, OAPEN/DOAB y Wikisource

**Files:**
- Create: `src/buscador/fuentes/google_books.py`, `src/buscador/fuentes/oapen_doab.py`, `src/buscador/fuentes/wikisource.py`, `tests/fixtures/google_books.json`, `tests/fixtures/oapen.json`, `tests/fixtures/wikisource.json`
- Test: `tests/test_fuentes_otras.py`
- Modify: `src/buscador/fuentes/__init__.py`

**Interfaces:**
- Produces: `GoogleBooks(clave: str | None = None)` (`nombre = "Google Books"`): `https://www.googleapis.com/books/v1/volumes` con `q`, `filter=free-ebooks`, `maxResults=limite` y `key` solo si hay clave; crea `Archivo` epub/pdf solo cuando `accessInfo.<formato>.isAvailable` es verdadero y hay `downloadLink`; `isbn` = `industryIdentifiers` de tipo `ISBN_13`.
- Produces: `Oapen()` (`nombre = "OAPEN"`) y `Doab()` (`nombre = "DOAB"`): API REST de DSpace (`/rest/search?query=…&expand=metadata,bitstreams`) en `https://library.oapen.org` y `https://directory.doabooks.org`; título y autores salen de `dc.title` y `dc.contributor.author`; archivos de los `bitstreams` con `mimeType` `application/pdf` o `application/epub+zip`, URL `<base><retrieveLink>`. Ambas comparten una clase base interna.
- Produces: `Wikisource(idiomas: list[str])` (`nombre = "Wikisource"`): por cada idioma, `https://<idioma>.wikisource.org/w/api.php` con `action=query&list=search&srsearch=…&format=json`; cada hallazgo es un `Resultado` con `Archivo` epub `https://ws-export.wmcloud.org/?format=epub&lang=<idioma>&page=<titulo>` (título codificado con `params`, no a mano) y `pagina` = URL de la página.
- Modifica `construir_fuentes` para incluir las tres (Google Books con `config.google_books_clave`, Wikisource con `config.wikisource_idiomas`).

- [ ] **Step 1: Pruebas:** `test_google_books_solo_con_descarga_disponible` (un volumen sin `isAvailable` no genera archivo); `test_google_books_sin_clave_no_envia_key`; `test_oapen_extrae_pdf_de_bitstreams`; `test_doab_usa_su_propio_dominio`; `test_wikisource_busca_en_cada_idioma` (2 idiomas → 2 peticiones; resultados de ambos); `test_wikisource_consulta_con_caracteres_especiales` (el título con `&` y `#` queda en `params` del exportador); `test_cada_fuente_lanza_ErrorFuente_ante_500`.
- [ ] **Step 2:** `pytest tests/test_fuentes_otras.py -v`. FAIL.
- [ ] **Step 3:** Implementar las tres.
- [ ] **Step 4:** Verde.
- [ ] **Step 5: Commit** `fuentes Google Books, OAPEN, DOAB y Wikisource`.

### Task 7: Orquestador de búsqueda y enlaces externos

**Files:**
- Create: `src/buscador/busqueda.py`
- Test: `tests/test_busqueda.py`

**Interfaces:**
- Consumes: `Fuente`, `fusionar`, `ordenar`, `Grupo`.
- Produces: `Filtros(idioma: str | None = None, formato: Literal["epub","pdf"] | None = None)`; `Respuesta(grupos: list[Grupo], avisos: list[str])`; `async def buscar_todo(consulta: str, fuentes: list[Fuente], cliente: httpx.AsyncClient, *, timeout: float, limite: int, filtros: Filtros = Filtros()) -> Respuesta`; `def enlaces_externos(consulta: str) -> list[dict[str, str]]` con claves `nombre` y `url` para Standard Ebooks, HathiTrust y Biblioteca Virtual Miguel de Cervantes, con la consulta codificada en la URL.

- [ ] **Step 1: Pruebas** (con fuentes falsas definidas en la prueba):
  - `test_consulta_vacia_no_llama_a_ninguna_fuente` (**Review Focus 1**): `""` y `"   "` → `Respuesta([], [])` y ninguna fuente fue llamada.
  - `test_fuente_lenta_da_aviso_y_el_resto_responde`: una fuente que duerme más que `timeout` → aviso `"<nombre> no respondió"` y los resultados de la otra presentes.
  - `test_fuente_con_error_da_aviso`: `ErrorFuente` → mismo aviso.
  - `test_todas_fallan_devuelve_cero_grupos_y_un_aviso_por_fuente`.
  - `test_filtro_formato_descarta_grupos_sin_ese_formato`; `test_filtro_idioma_conserva_los_de_idioma_desconocido` (idioma `None` no se descarta).
  - `test_enlaces_externos_codifican_la_consulta`: con `"cañón & luz"` ninguna URL contiene un espacio ni `&` suelto de la consulta; hay exactamente 3 enlaces.
- [ ] **Step 2:** `pytest tests/test_busqueda.py -v`. FAIL.
- [ ] **Step 3:** Implementar con `asyncio.gather` + `asyncio.wait_for` por fuente; cualquier excepción distinta de `ErrorFuente` también se convierte en aviso (nunca rompe la búsqueda).
- [ ] **Step 4:** Verde.
- [ ] **Step 5: Commit** `búsqueda en paralelo y enlaces externos`.

### Task 8: Búsqueda web opcional (B)

**Files:**
- Create: `src/buscador/web.py`, `tests/fixtures/brave.json`
- Test: `tests/test_web.py`

**Interfaces:**
- Consumes: `Fuente`, `Resultado`, `Archivo`.
- Produces: `class BuscadorWeb(clave: str, dominios_excluidos: list[str])` con `nombre = "Web (sin verificar)"`; implementa `Fuente`. Hace dos consultas a `https://api.search.brave.com/res/v1/web/search` (cabecera `X-Subscription-Token`, `count=limite`): `"<consulta> filetype:epub"` y `"<consulta> filetype:pdf"`. Cada hallazgo es un `Resultado(verificado=False)`; si la ruta de la URL termina en `.epub` o `.pdf` lleva un `Archivo` de ese formato, si no, solo `pagina`. Se descartan los hallazgos cuyo dominio contiene alguna cadena de `dominios_excluidos`.

- [ ] **Step 1: Pruebas:** `test_resultados_marcados_sin_verificar`; `test_url_directa_genera_archivo_y_otra_solo_pagina`; `test_excluye_dominios_de_bibliotecas_sombra` (un hallazgo en `libgen.example` no aparece); `test_envia_token_y_no_otro_dato` (la cabecera `X-Subscription-Token` es la clave y `User-Agent == "buscador-libros/0.1"`); `test_error_http_lanza_ErrorFuente`.
- [ ] **Step 2:** `pytest tests/test_web.py -v`. FAIL.
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** Verde.
- [ ] **Step 5: Commit** `búsqueda web opcional con Brave`.

### Task 9: Descargas

**Files:**
- Create: `src/buscador/descargas.py`
- Test: `tests/test_descargas.py`

**Interfaces:**
- Produces: `class ErrorDescarga(Exception)`; `def nombre_seguro(autores: list[str], titulo: str, formato: str) -> str` (devuelve `"Autor - Título.ext"`); `async def descargar(url: str, formato: Literal["epub","pdf"], nombre: str, carpeta: Path, cliente: httpx.AsyncClient) -> Path`.

- [ ] **Step 1: Pruebas:**
  - `test_nombre_seguro_quita_caracteres_de_windows` (**Review Focus 3**): `nombre_seguro(["A"], 'Qué: ¿cómo? "x" * / \\ |', "pdf")` no contiene ninguno de `<>:"/\|?*`.
  - `test_nombre_seguro_evita_nombres_reservados`: título `"CON"` → el nombre base no es `CON`.
  - `test_nombre_seguro_no_termina_en_punto_ni_espacio` y `test_nombre_seguro_limita_longitud` (≤ 150 caracteres con extensión, conserva `.pdf`).
  - `test_descarga_pdf_valido`: cuerpo que empieza por `%PDF-` → archivo creado con ese contenido.
  - `test_descarga_epub_valido`: un zip real con `mimetype` = `application/epub+zip` pasa.
  - `test_html_disfrazado_de_pdf_se_rechaza` (**Review Focus 4**): cuerpo `<html>…` → `ErrorDescarga` y la carpeta queda sin archivos (ni `.part`).
  - `test_zip_que_no_es_epub_se_rechaza`.
  - `test_no_descarga_dos_veces`: si el archivo existe, devuelve su ruta sin hacer ninguna petición.
  - `test_rechaza_esquemas_no_http`: `file:///etc/passwd` y `ftp://x` → `ErrorDescarga`.
  - `test_error_http_lanza_ErrorDescarga` (404).
- [ ] **Step 2:** `pytest tests/test_descargas.py -v`. FAIL.
- [ ] **Step 3:** Implementar: descarga en streaming a `<nombre>.part`, comprobación de firma al terminar, renombrado atómico; tope de 500 MB; sigue redirecciones; crea la carpeta si no existe. Sanea también espacios repetidos y caracteres de control.
- [ ] **Step 4:** Verde.
- [ ] **Step 5: Commit** `descargas con validación de archivo`.

### Task 10: Conversión con Calibre

**Files:**
- Create: `src/buscador/conversion.py`
- Test: `tests/test_conversion.py`

**Interfaces:**
- Produces: excepciones `CalibreNoEncontrado`, `ArchivoConDRM`, `PdfSinTexto`, `ErrorConversion` (todas con mensaje en español); `def buscar_calibre(ruta_config: str | None) -> str | None` (ruta de config, luego `shutil.which("ebook-convert")`, luego en Windows `C:\Program Files\Calibre2\ebook-convert.exe` y `C:\Program Files (x86)\Calibre2\ebook-convert.exe`); `def convertir(origen: Path, destino: Literal["epub","pdf"], carpeta: Path, calibre: str | None) -> Path`.

- [ ] **Step 1: Pruebas** (Calibre simulado con un script ejecutable en `tmp_path` que copia el origen al destino cambiando la extensión):
  - `test_epub_a_pdf_crea_el_archivo_en_la_carpeta`.
  - `test_sin_calibre_lanza_CalibreNoEncontrado_con_enlace`: el mensaje contiene `https://calibre-ebook.com/download`.
  - `test_pdf_cifrado_se_rechaza_como_drm` (PDF generado con `pypdf` y contraseña → `ArchivoConDRM`).
  - `test_epub_con_encryption_xml_de_drm_se_rechaza` (el `META-INF/encryption.xml` con un algoritmo que no sea la ofuscación de fuentes → `ArchivoConDRM`); `test_epub_con_solo_ofuscacion_de_fuentes_es_valido`.
  - `test_pdf_sin_texto_lanza_PdfSinTexto` (PDF de páginas en blanco).
  - `test_destino_igual_al_origen_lanza_ErrorConversion`.
  - `test_fallo_de_calibre_lanza_ErrorConversion` (script que sale con código 1; el mensaje incluye la última línea de su error).
- [ ] **Step 2:** `pytest tests/test_conversion.py -v`. FAIL.
- [ ] **Step 3:** Implementar con `subprocess.run([...], capture_output=True, timeout=600)`. Si el destino es EPUB y el origen es PDF, el mensaje de éxito no se decide aquí (la advertencia de formato la pone la interfaz).
- [ ] **Step 4:** Verde.
- [ ] **Step 5: Commit** `conversión EPUB y PDF con Calibre`.

### Task 11: API local (FastAPI) y arranque

**Files:**
- Create: `src/buscador/app.py`, `src/buscador/__main__.py`
- Test: `tests/test_app.py`

**Interfaces:**
- Consumes: todo lo anterior.
- Produces: `crear_app(config: Config | None = None, fuentes: list[Fuente] | None = None) -> FastAPI`. Endpoints:
  - `GET /api/estado` → `{"calibre": bool, "web": bool, "fuentes": [nombre, …]}`.
  - `GET /api/buscar?q=&idioma=&formato=&web=0|1` → `{"grupos": [...], "avisos": [...], "enlaces_externos": [...]}`. `q` vacío → 400 `{"detail": "Escribe algo para buscar"}`; `web=1` sin clave → 400 con explicación.
  - `POST /api/descargar` (`{url, formato, titulo, autores}`) → `{"ruta": str}`.
  - `POST /api/convertir` (`{ruta, destino}`) → `{"ruta": str, "aviso": str | None}` (aviso de calidad cuando el origen es PDF). `ruta` debe estar dentro de la carpeta de descargas, si no 400.
  - `GET /` sirve `static/index.html`; `/static/…` el resto.
  - Un middleware responde 403 si `Host` no es `127.0.0.1:<puerto>` o `localhost:<puerto>`, o si hay `Origin` y no es `http://127.0.0.1:<puerto>` ni `http://localhost:<puerto>`.
  - Errores de descarga/conversión → 422 con el mensaje en español; las operaciones de conversión se ejecutan con `asyncio.to_thread`.
- `__main__.py`: `uvicorn.run(crear_app(), host="127.0.0.1", port=config.puerto)` y escribe en consola la URL.

- [ ] **Step 1: Pruebas** (`TestClient(app, base_url="http://127.0.0.1:8000")`, fuentes falsas inyectadas):
  - `test_buscar_vacio_devuelve_400` (**Review Focus 1**).
  - `test_buscar_devuelve_grupos_y_enlaces_externos`.
  - `test_todas_las_fuentes_fallan_responde_200_con_avisos`.
  - `test_buscar_web_sin_clave_da_400`.
  - `test_host_ajeno_da_403` y `test_origin_ajeno_da_403` (**Review Focus 5**, también para un `POST`).
  - `test_descargar_y_convertir_flujo_feliz` (descarga simulada con respx + Calibre simulado; devuelve rutas dentro de las carpetas configuradas).
  - `test_convertir_ruta_fuera_de_descargas_da_400` (`../../etc/passwd`).
  - `test_estado_refleja_calibre_y_clave_de_brave`.
  - `test_raiz_sirve_el_html`.
- [ ] **Step 2:** `pytest tests/test_app.py -v`. FAIL.
- [ ] **Step 3:** Implementar. El `AsyncClient` de httpx se crea al arrancar (lifespan) con `User-Agent: buscador-libros/0.1` y `follow_redirects=True`.
- [ ] **Step 4:** Verde, y `python -m buscador` arranca (`curl http://127.0.0.1:8000/api/estado` responde).
- [ ] **Step 5: Commit** `API local y arranque`.

### Task 12: Interfaz web

**Files:**
- Create: `src/buscador/static/index.html`, `src/buscador/static/estilos.css`, `src/buscador/static/app.js`
- Test: `tests/test_interfaz.py`

**Interfaces:**
- Consumes: los endpoints de la tarea 11.
- Produces: página única con título `Buscador de libros EPUB y PDF`.

Diseño (seguir la guía de diseño de la sesión):
- `:root` al principio de `estilos.css` con tokens: `--papel`, `--tinta`, `--acento` (azul cobalto, nunca crema/terracota ni degradado morado), `--linea`, `--ok`, `--aviso` y `--f-titulo` (Bricolage Grotesque) / `--f-texto` (IBM Plex Sans), con pila de respaldo. Comentario de una línea con la idea de composición: *una columna de catálogo con fichas*. Paleta clara completa en `:root`, redefinida bajo `@media (prefers-color-scheme: dark)` guardado con `:root:not([data-theme="light"])` y bajo `:root[data-theme="dark"]`; `body` con fondo desde token.
- Arriba: caja de búsqueda y botón "Buscar"; debajo, filtros de idioma y formato, casillas de fuentes y la casilla "Incluir búsqueda web (sin verificar)" (desactivada con explicación si `/api/estado` dice `web: false`).
- Ficha de resultado: título, autores, idioma en código ISO, año, ISBN, tamaño en MB, chips con las fuentes, insignias `EPUB` / `PDF`, botones "Descargar EPUB", "Descargar PDF", "Descargar y convertir → PDF/EPUB", "Ver página". Los resultados web llevan la etiqueta "Sin verificar" y un aviso visible. Aviso de calidad al convertir PDF → EPUB.
- Estados de cada botón: "Descargando…", "Convirtiendo…", y al terminar la ruta del archivo; errores en español con qué hacer.
- Estado inicial completo (nunca un cascarón vacío): panel con "Calibre: encontrado / no encontrado (cómo instalarlo)", "Búsqueda web: activa / necesita clave de Brave", lista de fuentes, y tres búsquedas de ejemplo en chips ("Don Quijote", "Julio Verne", "cálculo diferencial") que lanzan la búsqueda al pulsarlas.
- Bloque "Buscar también en…" con los enlaces externos de la respuesta. Avisos tipo "Internet Archive no respondió" sobre la lista.
- Foco visible, `prefers-reduced-motion` respetado, ancho de texto ≈ 65 caracteres, margen lateral ≥ 16 px, una columna en móvil, `id` estable en cada control.

- [ ] **Step 1: Pruebas:** `test_html_tiene_titulo_y_controles` (el HTML servido en `/` contiene el título, `id="q"`, `id="web"` y `id="resultados"`); `test_css_define_tokens_y_modo_oscuro` (contiene `--acento`, `prefers-color-scheme: dark` y `[data-theme="dark"]`); `test_js_usa_solo_rutas_de_la_api` (las rutas `/api/...` citadas en `app.js` existen en `crear_app`).
- [ ] **Step 2:** `pytest tests/test_interfaz.py -v`. FAIL.
- [ ] **Step 3:** Escribir los tres archivos. El JS construye los nodos con `textContent` (nunca `innerHTML` con datos de fuentes) para que un título con `<script>` no se ejecute.
- [ ] **Step 4:** Verde. Revisión visual una sola vez: abrir la app con fuentes de ejemplo y tomar una captura con Playwright (ya instalado) a `deviceScaleFactor: 2`; una pasada de correcciones.
- [ ] **Step 5: Commit** `interfaz web`.

### Task 13: Verificación en vivo y README

**Files:**
- Create: `scripts/verificar_fuentes.py`, `tests/test_verificar.py`
- Modify: `README.md`

**Interfaces:**
- Consumes: `construir_fuentes`, `cargar_config`.
- Produces: `async def main(argv: list[str], fuentes: list[Fuente] | None = None) -> int`: para cada fuente imprime una línea `nombre · N resultados · M con archivo · primer título · X.X s` o `nombre · ERROR · motivo`; devuelve 0 si todas respondieron y 1 si alguna falló. Uso: `python scripts/verificar_fuentes.py "don quijote"`.

- [ ] **Step 1: Pruebas:** `test_imprime_una_linea_por_fuente` (con dos fuentes falsas, `capsys` muestra 2 líneas con sus nombres); `test_codigo_1_si_alguna_falla`.
- [ ] **Step 2:** `pytest tests/test_verificar.py -v`. FAIL.
- [ ] **Step 3:** Implementar el script. README completo: qué hace; aviso de uso legal (fuentes abiertas, sin DRM, la opción web es "sin verificar" y la responsabilidad es de quien descarga); instalación en Windows (`cd C:\PROYECTOS`, `git clone https://github.com/Deart722/Buscador-de-Libros-Ebook-PDF.git`, `python -m venv .venv`, `.venv\Scripts\activate`, `pip install -e .`); instalar Calibre; copiar `config.example.toml` a `config.toml`; obtener clave de Brave; `python -m buscador` y abrir `http://127.0.0.1:8000`; cómo correr `verificar_fuentes.py` y las pruebas; tabla de fuentes.
- [ ] **Step 4:** `pytest -v` completo en verde.
- [ ] **Step 5: Commit** `verificación en vivo y documentación` y `git push origin main`.

---

## Autorrevisión

- **Cobertura del diseño:** búsqueda en todos los campos y filtros (2, 7); fuentes (4, 5, 6) y enlaces externos (7); opción B (8, 11, 12); descarga y no repetir (9); conversión con avisos de DRM, escaneado y calidad (10, 12); `config.toml` (3); carpetas por defecto (3, 9, 10); interfaz con estados y avisos (12); pruebas y comprobación en vivo (todas, 13); exclusión de dominios (3, 8).
- **Consistencia de tipos:** `Resultado`, `Archivo`, `Grupo` y `ErrorFuente` se definen en la tarea 2 y se usan con los mismos nombres en 4–8; `Filtros` y `Respuesta` en 7 se usan en 11; `Config` en 3 se usa en 4–6, 9–11.
- **Proporción:** las tareas llevan firmas, nombres de prueba y valores del diseño; los cuerpos los escribe quien implementa.
