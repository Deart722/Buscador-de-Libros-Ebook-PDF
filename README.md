# Buscador de Libros EPUB y PDF (Ebook Search)

Escribe un título, autor, tema o ISBN y busca a la vez en varias bibliotecas abiertas. Descarga el EPUB o PDF que elijas y conviértelo de un formato al otro. Todo funciona en tu computadora, en una página local.

*Search open ebook libraries (EPUB/PDF) from one box, download, and convert between formats. Runs locally on 127.0.0.1.*

## Qué incluye

| Fuente | Qué ofrece |
|---|---|
| Project Gutenberg | Clásicos de dominio público (sobre todo EPUB) |
| Internet Archive | Libros de descarga abierta (no los de préstamo) |
| Open Library | Datos del libro (ISBN) y enlace al ejemplar digital |
| Google Books | Solo libros de lectura completa gratuita |
| OAPEN y DOAB | Libros académicos de acceso abierto |
| Wikisource | Textos de dominio público, exportados a EPUB |
| Standard Ebooks, HathiTrust, Biblioteca Virtual Miguel de Cervantes | Enlaces de búsqueda con tu consulta ya escrita |
| Búsqueda web *(opcional, sin verificar)* | Archivos sueltos de toda la web, con tu propia clave de Brave Search |

## Uso responsable

- Las fuentes incluidas ofrecen obras de dominio público o de acceso abierto. La búsqueda web es **sin verificar**: no se puede comprobar que cada archivo sea legal ni que sea el libro correcto. La responsabilidad de lo que descargues es tuya.
- No se buscan sitios de descarga pirata ni bibliotecas "sombra" (hay una lista de exclusión en la búsqueda web).
- No se quita DRM. Si un archivo tiene protección, se te avisa y no se convierte.
- No hay OCR: un PDF escaneado (solo imágenes) no se puede convertir a EPUB. Un PDF → EPUB puede quedar con el formato desordenado.

## Instalación en Windows

Necesitas [Python 3.11 o superior](https://www.python.org/downloads/) y, para convertir, [Calibre](https://calibre-ebook.com/download).

```powershell
cd C:\PROYECTOS
git clone https://github.com/Deart722/Buscador-de-Libros-Ebook-PDF.git
cd Buscador-de-Libros-Ebook-PDF
python -m venv .venv
.venv\Scripts\activate
pip install -e .
copy config.example.toml config.toml
python -m buscador
```

Abre <http://127.0.0.1:8000>. La aplicación solo escucha en tu propia computadora.

En Linux o macOS: `source .venv/bin/activate` en lugar de `.venv\Scripts\activate`.

## Configuración (`config.toml`)

Copia `config.example.toml` y quita el `#` de lo que quieras cambiar:

- Carpetas: por defecto `~/Libros/descargas` y `~/Libros/convertidos`.
- `[calibre] ruta`: solo si `ebook-convert` no se encuentra solo (en Windows se busca en `C:\Program Files\Calibre2`).
- `[brave] clave`: para activar la búsqueda web. Consigue una clave propia en <https://brave.com/search/api/> (tiene plan gratuito).
- `[google_books] clave`: opcional, sube el límite de uso.

## Comprobar que las fuentes responden

Las pruebas automáticas usan respuestas guardadas. Para ver qué fuentes responden de verdad desde tu conexión:

```powershell
python scripts\verificar_fuentes.py "don quijote"
```

Imprime una línea por fuente (`nombre · resultados · con archivo · primer título · tiempo`) y termina con código 1 si alguna falló. Las respuestas de OAPEN, DOAB y Wikisource se escribieron según su documentación y conviene confirmarlas así.

## Desarrollo

```powershell
pip install -e ".[dev]"
pytest
```

El diseño y el plan están en `docs/superpowers/`.

## Licencia

[MIT](LICENSE).
