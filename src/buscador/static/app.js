"use strict";

const $ = (id) => document.getElementById(id);
const urlSegura = (url) => /^https?:\/\//i.test(url);
let estado = { calibre: false, web: false, fuentes: [] };

// Crea nodos con textContent: los datos de las fuentes nunca se interpretan como HTML.
function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(props)) {
    if (clave === "class") nodo.className = valor;
    else if (clave.startsWith("on")) nodo.addEventListener(clave.slice(2), valor);
    else if (valor === true) nodo.setAttribute(clave, "");
    else if (valor !== false && valor != null) nodo.setAttribute(clave, valor);
  }
  return agregar(nodo, hijos);
}

// Como append, pero ignora null/false y aplana listas (append nativo los escribiría como texto).
function agregar(nodo, ...hijos) {
  for (const hijo of hijos.flat(Infinity)) if (hijo != null && hijo !== false) nodo.append(hijo);
  return nodo;
}

function vaciar(nodo) {
  nodo.replaceChildren();
}

async function api(ruta, opciones) {
  let respuesta;
  try {
    respuesta = await fetch(ruta, opciones);
  } catch {
    throw new Error("No se pudo conectar con el programa. ¿Sigue abierto `python -m buscador`?");
  }
  let datos = null;
  try {
    datos = await respuesta.json();
  } catch {
    /* sin cuerpo JSON */
  }
  if (!respuesta.ok) {
    throw new Error(typeof datos?.detail === "string" ? datos.detail : "Algo salió mal. Inténtalo otra vez.");
  }
  return datos;
}

const enviar = (cuerpo) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(cuerpo),
});

function pintarEstado() {
  const calibre = $("estado-calibre");
  vaciar(calibre);
  agregar(calibre,
    el("span", { class: "punto " + (estado.calibre ? "ok" : "falta") }),
    estado.calibre
      ? "Calibre (conversión): encontrado"
      : "Calibre (conversión): no encontrado. ",
    estado.calibre ? null : el("a", { href: "https://calibre-ebook.com/download", target: "_blank", rel: "noopener" }, "Instálalo para poder convertir"),
  );
  const web = $("estado-web");
  vaciar(web);
  agregar(web,
    el("span", { class: "punto " + (estado.web ? "ok" : "falta") }),
    estado.web ? "Búsqueda web: activa" : "Búsqueda web: necesita tu clave de Brave Search en config.toml",
  );
  $("web").disabled = !estado.web;
  if (!estado.web) $("web").checked = false;

  if (estado.fuentes.length) {
    const marcadas = new Set(fuentesMarcadas());
    const hayMarcas = marcadas.size > 0;
    const caja = $("fuentes");
    vaciar(caja);
    for (const nombre of estado.fuentes) {
      const casilla = el("input", { type: "checkbox", value: nombre });
      casilla.checked = hayMarcas ? marcadas.has(nombre) : true;
      agregar(caja, el("label", { class: "chip" }, casilla, " " + nombre));
    }
  }
}

const fuentesMarcadas = () =>
  [...document.querySelectorAll("#fuentes input:checked")].map((c) => c.value);

async function cargarEstado() {
  try {
    estado = await api("/api/estado");
  } catch (error) {
    mostrarAviso(error.message);
  }
  pintarEstado();
}

function mostrarAviso(texto) {
  agregar($("avisos"), el("p", { class: "aviso-fuente" }, texto));
}

function mb(bytes) {
  return (bytes / 1048576).toLocaleString("es", { maximumFractionDigits: 1 }) + " MB";
}

async function descargarYConvertir(boton, mensaje, grupo, formato, destino) {
  const archivo = grupo.archivos.find((a) => a.formato === formato);
  const botones = boton.closest(".acciones").querySelectorAll("button");
  botones.forEach((b) => (b.disabled = true));
  mensaje.className = "progreso";
  try {
    mensaje.textContent = "Descargando…";
    const bajado = await api("/api/descargar", enviar({ url: archivo.url, formato, titulo: grupo.titulo, autores: grupo.autores }));
    let texto = "Guardado en " + bajado.ruta;
    if (destino) {
      mensaje.textContent = "Convirtiendo…";
      const convertido = await api("/api/convertir", enviar({ ruta: bajado.ruta, destino }));
      texto += "\nConvertido en " + convertido.ruta;
      if (convertido.aviso) texto += "\n" + convertido.aviso;
    }
    mensaje.textContent = texto;
    mensaje.className = "progreso ok";
  } catch (error) {
    mensaje.textContent = error.message;
    mensaje.className = "progreso error";
  } finally {
    botones.forEach((b) => (b.disabled = b.dataset.necesitaCalibre === "1" && !estado.calibre));
  }
}

function pintarFicha(grupo) {
  const mensaje = el("p", { class: "progreso", role: "status" });
  grupo = { ...grupo, archivos: grupo.archivos.filter((a) => urlSegura(a.url)) };
  const formatos = [...new Set(grupo.archivos.map((a) => a.formato))];
  const datos = [grupo.idioma, grupo.anio, grupo.isbn && "ISBN " + grupo.isbn].filter(Boolean).join(" · ");
  const acciones = el("div", { class: "acciones" });

  for (const formato of formatos) {
    const otro = formato === "epub" ? "pdf" : "epub";
    agregar(acciones,
      el("button", { type: "button", class: "boton", onclick: (e) => descargarYConvertir(e.currentTarget, mensaje, grupo, formato, null) }, "Descargar " + formato.toUpperCase()),
    );
    const convertir = el(
      "button",
      {
        type: "button",
        class: "boton",
        "data-necesita-calibre": "1",
        disabled: !estado.calibre,
        title: estado.calibre ? null : "Necesitas instalar Calibre para convertir",
        onclick: (e) => descargarYConvertir(e.currentTarget, mensaje, grupo, formato, otro),
      },
      `Descargar y convertir → ${otro.toUpperCase()}`,
    );
    agregar(acciones, convertir);
  }
  for (const [fuente, url] of Object.entries(grupo.paginas)) {
    if (!urlSegura(url)) continue;
    agregar(acciones, el("a", { class: "boton", href: url, target: "_blank", rel: "noopener noreferrer" }, "Ver página (" + fuente + ")"));
  }

  return el(
    "article",
    { class: "ficha" + (grupo.verificado ? "" : " sin-verificar") },
    el("h3", {}, grupo.titulo),
    grupo.autores.length ? el("p", { class: "autores" }, grupo.autores.join("; ")) : null,
    datos ? el("p", { class: "meta" }, datos) : null,
    formatos.length
      ? el("div", { class: "formatos" }, grupo.archivos.map((a) => el("span", { class: "insignia" }, a.formato.toUpperCase() + (a.tamano ? " " + mb(a.tamano) : ""))))
      : el("p", { class: "meta" }, "Sin descarga directa: abre la página de la fuente."),
    grupo.verificado ? null : el("p", { class: "nota" }, el("span", { class: "etiqueta aviso" }, "sin verificar"), " Revisa la página antes de descargar: no puedo comprobar que el archivo sea legal ni el libro correcto."),
    el("p", { class: "fuentes-ficha" }, "Fuentes: " + grupo.fuentes.join(", ")),
    acciones,
    mensaje,
  );
}

function pintarExternos(enlaces) {
  const caja = $("externos");
  vaciar(caja);
  if (!enlaces.length) return;
  agregar(caja,
    el("h2", {}, "Buscar también en"),
    el("ul", {}, enlaces.filter((e) => urlSegura(e.url)).map((e) => el("li", {}, el("a", { href: e.url, target: "_blank", rel: "noopener noreferrer" }, e.nombre)))),
  );
}

async function buscar() {
  const q = $("q").value.trim();
  vaciar($("avisos"));
  if (!q) {
    mostrarAviso("Escribe algo para buscar.");
    return;
  }
  const marcadas = fuentesMarcadas();
  const web = $("web").checked;
  if (!marcadas.length && !web) {
    mostrarAviso("Elige al menos una fuente.");
    return;
  }
  const params = new URLSearchParams({ q, web: web ? "1" : "0", fuentes: marcadas.length ? marcadas.join(",") : "_ninguna" });
  if ($("idioma").value) params.set("idioma", $("idioma").value);
  const formato = document.querySelector('input[name="formato"]:checked').value;
  if (formato) params.set("formato", formato);

  $("buscar").disabled = true;
  const resultados = $("resultados");
  vaciar(resultados);
  agregar(resultados, el("p", { class: "vacio" }, "Buscando en " + (marcadas.length + (web ? 1 : 0)) + " fuentes…"));
  try {
    const datos = await api("/api/buscar?" + params);
    vaciar(resultados);
    datos.avisos.forEach(mostrarAviso);
    agregar(resultados,
      el("p", { class: "cuenta" }, datos.grupos.length === 1 ? "1 resultado" : datos.grupos.length + " resultados"),
      datos.grupos.length ? null : el("p", { class: "vacio" }, "No encontré nada. Prueba con menos palabras, quita el filtro de idioma o formato, o usa los enlaces de abajo."),
      datos.grupos.map(pintarFicha),
    );
    pintarExternos(datos.enlaces_externos);
  } catch (error) {
    vaciar(resultados);
    mostrarAviso(error.message);
  } finally {
    $("buscar").disabled = false;
  }
}

$("form-busqueda").addEventListener("submit", (e) => {
  e.preventDefault();
  buscar();
});
$("ejemplos").addEventListener("click", (e) => {
  const q = e.target.dataset?.q;
  if (q) {
    $("q").value = q;
    buscar();
  }
});
cargarEstado();
