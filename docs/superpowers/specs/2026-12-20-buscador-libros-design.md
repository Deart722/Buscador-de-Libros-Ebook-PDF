# Buscador y conversor de libros (EPUB / PDF) — Diseño

Fecha: 2026-12-20 · Estado: aprobado por la persona (2026-12-20)

## Intención y por qué

La persona quiere, para **consumo propio**, escribir una búsqueda y encontrar
libros en formato EPUB o PDF repartidos por internet (bibliotecas y páginas),
descargarlos y, si hace falta, convertirlos de un formato al otro.

Hoy tendría que entrar sitio por sitio, buscar en cada uno y luego abrir una
herramienta aparte para convertir. El proyecto junta todo en un solo sitio.

## Objetivos

- Una sola caja de búsqueda que mire en **todos los campos** (título, autor,
  tema, ISBN, idioma, año y, donde la fuente lo permita, el texto del libro).
- Buscar a la vez en varias fuentes legales y abiertas, y mostrar los resultados
  juntos, sin duplicados.
- Descargar el EPUB o PDF elegido.
- Convertir EPUB → PDF y PDF → EPUB.
- Opcional: ampliar la búsqueda a la web general (opción B), claramente marcada
  como "sin verificar".

## No objetivos

- OCR de PDFs escaneados (si el PDF es solo imagen, se avisa y no se convierte).
- Otros formatos (MOBI, AZW, DOCX…). Se pueden añadir después.
- Cuentas de usuario, uso desde internet o multiusuario. Es una herramienta local.
- Aplicación móvil.

## Anti-objetivos (aunque funcione, sería un fracaso)

- Apuntar a sitios de descarga pirata o bibliotecas "sombra", o ayudar a
  encontrarlos.
- Quitar protección DRM de libros comprados. Si un archivo tiene DRM, se informa
  y se detiene.
- Que una fuente caída o lenta bloquee toda la búsqueda.

## Restricciones

- Se usa en la computadora de la persona. El servidor escucha solo en
  `127.0.0.1`.
- Necesita **Calibre** (`ebook-convert`) instalado para convertir. Si no está,
  la búsqueda y la descarga funcionan igual y la conversión muestra un aviso
  claro con cómo instalarlo.
- En la sesión de desarrollo, solo algunos sitios de internet son accesibles, así
  que las pruebas automáticas usan respuestas guardadas. Las pruebas en vivo las
  hace la persona en su computadora.
- Las peticiones a las fuentes usan un nombre de cliente genérico, sin datos
  personales.

## Approaches (alternativas consideradas)

| | Qué es | Pros | Contras |
|---|---|---|---|
| **A** | Metabuscador de catálogos abiertos | Fiable, rápido, buenos metadatos | Sobre todo dominio público y acceso abierto |
| **B** | A + buscador web general (`filetype:epub/pdf`) | Llega a más sitios | Ruidoso, no se puede verificar la legalidad de cada archivo |
| **C** | Solo 1–2 fuentes | Lo más simple | Se queda corto |

**Elegida por la persona: A + B opcional.** B queda apagada por defecto.

## Diseño

### Cómo se usa

Aplicación web local (se abre en `http://127.0.0.1:8000`):

```
[ caja de búsqueda..............................] [Buscar]
Idioma: [cualquiera ▾]  Formato: (•) cualquiera ( ) EPUB ( ) PDF
Fuentes: [x] Gutenberg [x] Internet Archive [x] Open Library ...
[ ] Incluir búsqueda web (sin verificar)

Resultados (24)
─────────────────────────────────────────────────────────────
Don Quijote de la Mancha — Miguel de Cervantes · es · 1605
Fuentes: Gutenberg, Internet Archive      Formatos: EPUB, PDF
[Descargar EPUB] [Descargar PDF] [Descargar y convertir → PDF] [Ver página]
─────────────────────────────────────────────────────────────
```

- Los resultados web (B) llevan una etiqueta "Sin verificar" y un aviso.
- Cada descarga o conversión muestra su avance y, al terminar, la ruta del archivo.

### Fuentes (cada una es un módulo independiente)

| Fuente | Cómo se consulta | Notas |
|---|---|---|
| Project Gutenberg | Gutendex (API pública) | Casi todo EPUB |
| Internet Archive | API de búsqueda y de metadatos | Solo ítems de descarga abierta (no los de préstamo) |
| Open Library | `search.json` | Enlaza con Internet Archive; se deduplica |
| Google Books | API `volumes` con `filter=free-ebooks` | Solo lectura completa gratuita; clave opcional |
| DOAB / OAPEN | Sus APIs | Libros académicos de acceso abierto |
| Wikisource | API de MediaWiki + exportador de EPUB de Wikimedia | |
| Standard Ebooks | Enlace de búsqueda externo | Decidido al planificar: no hay acceso en vivo para verificar su API, así que solo se ofrece el enlace con la consulta ya escrita |
| HathiTrust | Enlace de búsqueda externo | Igual que Standard Ebooks |
| Biblioteca Virtual Miguel de Cervantes | Enlace de búsqueda externo | Igual que Standard Ebooks |

Regla: cada módulo devuelve resultados con descarga directa o, si no es
posible, solo el enlace a la página. Una fuente que al verificarla no sirva se
descarta y se avisa; no se fuerza.

### Búsqueda en todos los campos

- El texto de la caja se envía tal cual a la búsqueda "general" de cada fuente,
  que ya mira varios campos.
- Filtros opcionales: idioma y formato, aplicados después sobre los resultados.
- Fusión: se normalizan título y autor (sin tildes, mayúsculas ni signos) y se
  agrupan duplicados; si hay ISBN, ese manda. Un grupo muestra todas sus fuentes
  y formatos.
- Orden: coincidencia en título y autor primero, luego el resto.
- Todas las fuentes se consultan en paralelo con un tiempo máximo (8 s por
  defecto). Si una falla o tarda, aparece "Internet Archive no respondió" y el
  resto se muestra igual.

### Opción B (búsqueda web)

- Usa la API de **Brave Search** con una clave propia de la persona (hay plan
  gratuito), guardada en un archivo de configuración local. Sin clave, la casilla
  aparece desactivada con una explicación.
- Consulta con `filetype:epub` y `filetype:pdf`.
- Excluye una lista corta de dominios de bibliotecas "sombra" conocidas.
- Los resultados web se marcan "Sin verificar". Si el enlace es un archivo
  directo, se puede descargar; si no, solo se abre la página.

### Descarga y conversión

- Las descargas van a `~/Libros/descargas/` con el nombre `Autor - Título.ext`.
- Las conversiones van a `~/Libros/convertidos/`.
- La conversión llama a `ebook-convert` de Calibre.
- Avisos honestos: PDF → EPUB puede dejar el formato desordenado; PDF sin texto
  (escaneado) no se puede convertir; archivo con DRM se rechaza.
- Si el archivo ya existe, no se descarga otra vez.

### Cómo se construye (decisiones mías, no acordadas)

- Python 3.11+, servidor **FastAPI**, cliente HTTP **httpx** asíncrono.
- Interfaz: una sola página HTML con JavaScript simple, sin framework.
- Configuración en un archivo `config.toml` (carpetas, tiempo máximo, clave de
  Brave, clave opcional de Google Books).
- Pruebas con `pytest`: cada módulo de fuente con respuestas guardadas, la
  fusión de duplicados, y el conversor con un `ebook-convert` simulado.
- Se instala y arranca con un comando (`python -m buscador`).

## Qué queda para quien construya

- Si más adelante se quiere, convertir en módulos con descarga directa los tres enlaces de búsqueda externos.
- Detalles de la interfaz (estilos, avance de descarga).
- Ajustar el tiempo máximo y el número de resultados por fuente.

## Decisiones que tomé yo (para que las revises)

1. Interfaz web local, no línea de comandos.
2. Brave Search como proveedor de B, con clave propia; otros buscadores se
   descartaron por depender de raspado frágil o no permitido.
3. Lista de exclusión de bibliotecas "sombra" en B.
4. Carpetas `~/Libros/descargas` y `~/Libros/convertidos`.
5. Sin OCR y solo EPUB ↔ PDF en esta primera versión.
6. Standard Ebooks, HathiTrust y la Biblioteca Virtual Miguel de Cervantes salen como enlaces de búsqueda externos ("Buscar también en…"), no como módulos con descarga directa.
7. El avance de descarga y conversión se muestra por estados ("Descargando…", "Convirtiendo…"), no con barra de bytes.
