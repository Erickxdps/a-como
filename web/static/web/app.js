// Une los datos con la pagina: guarda que se eligio y vuelve a escribir cada seccion.
import { $, abreEnlace, el, irA, precioPintado } from "./dom.js";
import { anioDe, aMes, bs, cantidad, cargar, comparar, descontarInflacion, enFrase, enLista, nombreDia, nombreMes, numero, porCategoria, referencias, unidadDe } from "./datos.js";
import { barrasCiudades, dibujar, filaCambio, filaSinCambio, opcion, opcionesConRecientes, poner } from "./piezas.js";
import * as hoy from "./hoy.js";
import * as mayorista from "./mayorista.js";
import * as canasta from "./canasta.js";

let datos;
const estado = {
  producto: "", ciudad: "", enBolivianosDeHoy: false,
  cantidades: new Map(), malas: new Set(), esEjemplo: true, guardada: false, canastaDe: "", // la ciudad con que se armo la lista
};

const nombreCiudad = (slug) => datos.ciudad(slug)?.nombre || slug;

const ancha = () => matchMedia("(min-width: 62rem)").matches;

/* ---------- Mes a mes ---------- */

function pintarPrecio(p, serie) {
  const cartel = $("cartel"), u = unidadDe(p), ciudad = nombreCiudad(estado.ciudad);
  const grupo = [...datos.categorias.keys()].indexOf(p.categoria || "Otros");
  document.body.dataset.cartulina = ["amarilla", "naranja", "verde", "rosada"][grupo % 4];

  if (!serie) {
    cartel.replaceChildren(
      el("p", { class: "cartel-nombre" }, p.nombre),
      el("p", { class: "cartel-vacio" }, "Sin precio"),
      el("p", { class: "cartel-pie" }, `en ${ciudad}`));
    const otras = datos.ciudades.filter((c) => datos.serie(p.slug, c.slug));
    $("cambios").replaceChildren(el("div", { class: "sin-serie" },
      el("dt", null, datos.todoApartado(p.slug, estado.ciudad)
        ? `La fuente trae ${enFrase(p.nombre)} en ${ciudad}, pero todos sus precios son dudosos y los apartamos.`
        : `La fuente no trae ${enFrase(p.nombre)} en ${ciudad}.`),
      el("dd", null, "Sí hay precio en:"),
      el("dd", { class: "opciones" }, otras.map((c) =>
        el("button", { type: "button", class: "boton", onclick: () => { elegir({ ciudad: c.slug }); $("ciudad").focus(); } }, c.nombre)))));
    poner("contexto", "");
    poner("nota-serie", "");
    $("monedas").hidden = true;
    dibujar("grafico-precio", null);
    return;
  }

  const mes = serie.ultimo, ahora = serie.en(mes), viejo = datos.ultimoMes - mes > 2;
  cartel.replaceChildren(
    el("p", { class: "cartel-nombre" }, p.nombre),
    precioPintado(bs(ahora)),
    el("p", { class: "cartel-pie" }, `${u.el} en ${ciudad}, `, el("strong", null, viejo ? `último dato: ${nombreMes(mes)}` : nombreMes(mes))),
    mayorista.lineaCartel(datos.mayorista, p, estado.ciudad) || "");

  // El indice de precios lleva todo a bolivianos del ultimo mes que tienen a la vez el indice y los precios.
  const ipc = datos.indicador("ipc"), base = Math.min(ipc?.ultimo ?? 0, datos.ultimoMes);
  const real = ipc?.en(mes) && ipc.en(base) ? descontarInflacion(serie, ipc, base) : null;
  const deHoy = Boolean(real) && estado.enBolivianosDeHoy, vista = deHoy ? real : serie;
  $("monedas").hidden = !real;
  $("moneda-epoca").setAttribute("aria-pressed", String(!deHoy));
  $("moneda-hoy").setAttribute("aria-pressed", String(deHoy));
  $("moneda-hoy").textContent = `de ${nombreMes(base)}`;

  const puntos = referencias(vista, mes);
  $("cambios").replaceChildren(...puntos.map((r) => r.mes === null
    ? filaSinCambio(r.titulo, "No hay precio para comparar")
    : filaCambio(r.titulo, r.mes, vista.en(r.mes), vista.en(mes), viejo ? ` hasta ${nombreMes(mes)}` : "",
      deHoy && r.mes !== base ? `en bolivianos de ${nombreMes(base)}; se pagaba ${bs(serie.en(r.mes))}` : "")));
  poner("contexto", !deHoy ? fraseInflacion(ipc, puntos[0].mes, mes) : [
    `Antes, con los mismos billetes se compraba más. Para comparar parejo, cada precio viejo se lleva a lo que valdría en ${nombreMes(base)}, según cuánto subieron desde entonces todos los precios del país (${ipc.nombre}).`,
    mes !== base && bs(vista.en(mes)) !== bs(ahora) && `Los ${bs(ahora)} de ${nombreMes(mes)} equivalen a ${bs(vista.en(mes))}.`,
  ].filter(Boolean).join(" "));

  dibujar("grafico-precio", vista.hasta(datos.ultimoMes), {
    titulo: `Precio de ${enFrase(p.nombre)} en ${ciudad}, por ${u.uno}${deHoy ? `, en bolivianos de ${nombreMes(base)}` : ""}`,
    marcas: puntos.map((r) => r.mes).filter((m) => m !== null),
  });

  const notas = [];
  if (p.nota) notas.push(p.nota);
  if (serie.fuenteHasta > mes) notas.push(`El último precio confiable de esta serie es de ${nombreMes(mes)}: los que la fuente trae después, hasta ${nombreMes(serie.fuenteHasta)}, son dudosos.`);
  else if (mes < datos.ultimoMes) notas.push(`El último precio de esta serie es de ${nombreMes(mes)}; después la fuente no trae más.`);
  if (serie.apartados) notas.push(serie.apartados === 1 ? "Apartamos 1 precio dudoso de esta serie." : `Apartamos ${numero(serie.apartados)} precios dudosos de esta serie.`);
  if (serie.convertidos) notas.push(serie.convertidos === 1 ? "Corregimos la unidad de 1 precio." : `Corregimos la unidad de ${numero(serie.convertidos)} precios.`);
  // Si el producto tiene nota propia, ahi ya dice como lo llama la base.
  if (serie.renombrados && !p.nota) notas.push(serie.renombrados === 1 ? "En 1 mes la base lo trae con el nombre de otro producto." : `En ${numero(serie.renombrados)} meses la base lo trae con el nombre de otro producto.`);
  poner("nota-serie", notas.join(" "));
}

/** Pone el cambio de un anio al lado del de todos los precios del pais. */
function fraseInflacion(ipc, antes, ahora) {
  if (antes === null || !(ipc?.en(antes) > 0 && ipc.en(ahora) > 0)) return "";
  const c = comparar(ipc.en(antes), ipc.en(ahora));
  const que = { sube: `subieron ${c.porcentaje}`, baja: `bajaron ${c.porcentaje}`, igual: "casi no se movieron" }[c.sentido];
  return `En ese año, todos los precios del país (${ipc.nombre}) ${que}.`;
}

/* ---------- Donde esta mas barato ---------- */

function pintarCiudades(p) {
  const u = unidadDe(p);
  const todas = datos.ciudades.map((c) => ({ c, serie: datos.serie(p.slug, c.slug) })).filter((f) => f.serie);
  // El mes mas nuevo que permita comparar: con dos ciudades o mas, si el producto se vende en varias.
  const cuantas = (m) => todas.filter((f) => f.serie.en(m) !== null).length;
  let mes = Math.max(...todas.map((f) => f.serie.ultimo));
  if (todas.length > 1) {
    const inicio = Math.min(...todas.map((f) => f.serie.desde));
    let m = mes;
    while (m > inicio && cuantas(m) < 2) m--;
    if (cuantas(m) > 1) mes = m;
  }
  const filas = todas.filter((f) => f.serie.en(mes) !== null)
    .map((f) => ({ ciudad: f.c, precio: f.serie.en(mes) }));
  const { barata, cara } = barrasCiudades("lista-ciudades", filas, estado.ciudad, (ciudad) => elegir({ ciudad }));

  if (filas.length === 1) {
    poner("resumen-ciudades", `Para ${enFrase(p.nombre)} solo hay precio en ${barata.ciudad.nombre}: ${bs(barata.precio)} ${u.el} en ${nombreMes(mes)}. No hay con qué comparar.`);
  } else if (barata.precio === cara.precio) {
    poner("resumen-ciudades", `${p.nombre} en el mercado, ${nombreMes(mes)}: el precio es el mismo en todas, ${bs(barata.precio)} ${u.el}.`);
  } else {
    poner("resumen-ciudades", `${p.nombre} en el mercado, ${nombreMes(mes)}: lo más barato está en ${barata.ciudad.nombre} y lo más caro en ${cara.ciudad.nombre}, ${bs(cara.precio - barata.precio)} más por ${u.uno}.`);
  }

  const sin = todas.filter((f) => f.serie.en(mes) === null).map((f) => `${f.c.nombre} (último precio: ${nombreMes(f.serie.ultimo)})`);
  const sinSerie = datos.ciudades.filter((c) => !datos.serie(p.slug, c.slug)), dudosas = sinSerie.filter((c) => datos.todoApartado(p.slug, c.slug));
  const nunca = sinSerie.filter((c) => !dudosas.includes(c)), nombres = (ciudades) => enLista(ciudades.map((c) => c.nombre));
  poner("nota-ciudades", [
    filas.length > 1 && "Toca una ciudad para ver su historia.",
    sin.length && `Sin dato en ${nombreMes(mes)}: ${enLista(sin)}.`,
    nunca.length && `La fuente no trae este producto en ${nombres(nunca)}.`,
    dudosas.length && `En ${nombres(dudosas)} lo trae, pero todos sus precios son dudosos y los apartamos.`,
  ].filter(Boolean).join(" "));
}

/* ---------- Con Bs 100 ---------- */

function pintarCien(p, serie) {
  const seccion = $("lista-cien");
  if (!serie) {
    seccion.replaceChildren();
    poner("resumen-cien", `No hay precio de ${enFrase(p.nombre)} en ${nombreCiudad(estado.ciudad)} para hacer la cuenta.`);
    poner("nota-cien", "");
    return;
  }
  const u = unidadDe(p), ahora = serie.ultimo, primero = serie.primero;
  // El mismo mes de varios anios: el primero que haya, uno cada tres o cuatro, 2020, el pasado y ahora.
  const mesDelAnio = (a) => serie.cercano(a * 12 + (ahora % 12), a * 12, a * 12 + 11);
  const fin = anioDe(ahora);
  const anios = [...new Set([anioDe(primero), 2013, 2016, 2020, fin - 1])].filter((a) => a >= anioDe(primero) && a < fin).sort((a, b) => a - b);
  const filas = [...anios.map(mesDelAnio).filter((m) => m !== null && m < ahora), ahora].map((mes) => ({ mes, alcanza: 100 / serie.en(mes) }));
  const maximo = Math.max(...filas.map((f) => f.alcanza));
  const porCuadro = [1, 2, 5, 10, 20, 50, 100, 200, 500].find((n) => maximo / n <= 22) || 1000;
  const columnas = Math.ceil(maximo / porCuadro);
  const nombreCantidad = (v) => `${cantidad(v)} ${cantidad(v) === "1" ? u.uno : u.varios}`;

  const antes = filas[0], hoy = filas[filas.length - 1];
  poner("resumen-cien", filas.length > 1
    ? `En ${nombreMes(antes.mes)} alcanzaba para ${nombreCantidad(antes.alcanza)} de ${enFrase(p.nombre)} en ${nombreCiudad(estado.ciudad)}. En ${nombreMes(hoy.mes)}, para ${nombreCantidad(hoy.alcanza)}.`
    : `En ${nombreMes(hoy.mes)} alcanza para ${nombreCantidad(hoy.alcanza)} de ${enFrase(p.nombre)} en ${nombreCiudad(estado.ciudad)}.`);

  seccion.replaceChildren(...filas.map((f) => {
    const llenos = f.alcanza / porCuadro;
    const tira = el("span", { class: "tira", "aria-hidden": "true" });
    tira.style.gridTemplateColumns = `repeat(${columnas}, minmax(0, 1fr))`;
    tira.style.maxWidth = `${columnas * 3.75}rem`;
    for (let i = 0; i < Math.ceil(llenos - 0.02); i++) {
      const lleno = el("i");
      lleno.style.width = `${Math.min(1, llenos - i) * 100}%`;
      tira.append(el("span", { class: "cuadro" }, lleno));
    }
    return el("li", { class: f === hoy && "ahora" },
      el("span", { class: "cuadros-mes" }, nombreMes(f.mes)), tira,
      el("span", { class: "cuadros-cantidad" }, `${cantidad(f.alcanza)} `, el("small", null, u.corta)));
  }));
  poner("nota-cien", `${porCuadro === 1 ? `Cada cuadro es 1 ${u.uno}` : `Cada cuadro son ${numero(porCuadro)} ${u.varios}`}. Se compara el mismo mes de cada año, o el más cercano con precio.`);
}

/* ---------- Mi canasta ---------- */

const pasoDe = (p) => (p.unidad === "unidad" ? 10 : 1);

/** Solo se listan los productos que ya estan en la canasta; el resto espera en "Agregar otro producto". */
function armarCanasta() {
  const enLaLista = datos.productos.filter((p) => estado.cantidades.has(p.slug));
  $("productos-canasta").replaceChildren(...enLaLista.map(renglon));
  const libres = datos.productos.filter((p) => !estado.cantidades.has(p.slug));
  $("agregar").closest("div").hidden = !libres.length;
  $("agregar").replaceChildren(el("option", { value: "" }, "Elegir…"),
    ...opcionesConRecientes(porCategoria(libres), (p) => datos.reciente(p.slug, estado.ciudad), `Sin datos recientes en ${nombreCiudad(estado.ciudad)}`));
  estado.canastaDe = estado.ciudad;
}

function renglon(p) {
  const u = unidadDe(p), id = `cuanto-${p.slug}`, salto = pasoDe(p);
  const campo = el("input", {
    id, type: "text", inputmode: "decimal", autocomplete: "off", maxlength: 8, "data-producto": p.slug,
    "aria-describedby": `${id}-precio`, oninput: (e) => cambiarCantidad(p.slug, e.target.value),
  });
  const mover = (signo) => () => {
    const v = Math.max(0, Math.min(canasta.MAXIMO, (canasta.leerCantidad(campo.value) || 0) + signo * salto));
    campo.value = escribirCantidad(v);
    cambiarCantidad(p.slug, campo.value);
  };
  return el("div", { class: "renglon" },
    el("label", { for: id }, p.nombre, el("span", { class: "solo-lector" }, `, ${u.varios} al mes`)),
    el("p", { class: "renglon-precio", id: `${id}-precio` }),
    el("div", { class: "pasos" },
      el("button", { type: "button", "aria-label": `Quitar ${salto} de ${p.nombre}`, onclick: mover(-1) }, "−"),
      campo,
      el("button", { type: "button", "aria-label": `Agregar ${salto} de ${p.nombre}`, onclick: mover(1) }, "+")),
    el("span", { class: "renglon-unidad", "aria-hidden": "true" }, u.corta));
}

function agregarProducto(slug) {
  if (!slug) return;
  estado.cantidades.set(slug, pasoDe(datos.producto(slug)));
  estado.esEjemplo = false;
  estado.guardada = canasta.guardar(estado.cantidades);
  armarCanasta();
  llenarCampos();
  pintarCanasta();
  $(`cuanto-${slug}`).focus();
}

const escribirCantidad = (v) => String(Math.round(v * 100) / 100).replace(".", ",");

function llenarCampos() {
  for (const campo of $("productos-canasta").querySelectorAll("input")) {
    campo.value = escribirCantidad(estado.cantidades.get(campo.dataset.producto) || 0);
  }
}

function cambiarCantidad(slug, texto) {
  const v = canasta.leerCantidad(texto);
  if (v === null) estado.malas.add(slug);
  else estado.malas.delete(slug);
  estado.cantidades.set(slug, v || 0);
  estado.esEjemplo = false;
  estado.guardada = canasta.guardar(estado.cantidades);
  pintarCanasta();
}

function ponerCanasta(cantidades, esEjemplo) {
  estado.cantidades = cantidades;
  estado.esEjemplo = esEjemplo;
  estado.malas.clear();
  armarCanasta();
  llenarCampos();
  pintarCanasta();
}

function pintarCanasta() {
  if (estado.canastaDe !== estado.ciudad) {
    if (estado.esEjemplo) estado.cantidades = canasta.canastaEjemplo(datos, estado.ciudad);
    armarCanasta();
    llenarCampos();
  }
  const ciudad = nombreCiudad(estado.ciudad);
  const c = canasta.cuenta(datos, estado.ciudad, estado.cantidades);
  poner("estado-canasta", estado.esEjemplo
    ? "Es un ejemplo: pon tus cantidades."
    : `Esta es tu canasta.${estado.guardada ? " Queda guardada en este navegador." : " Este navegador no deja guardarla: se pierde al cerrar."}`);

  for (const p of datos.productos.filter((x) => estado.cantidades.has(x.slug))) {
    const id = `cuanto-${p.slug}`, cuanto = estado.cantidades.get(p.slug) || 0, mala = estado.malas.has(p.slug);
    const serie = datos.serie(p.slug, estado.ciudad), precio = serie?.en(c.mes) ?? null, u = unidadDe(p);
    const nota = $(`${id}-precio`);
    $(id).setAttribute("aria-invalid", String(mala));
    nota.classList.toggle("alerta", mala || (precio === null && cuanto > 0));
    nota.textContent = mala ? `Pon un número de 0 a ${numero(canasta.MAXIMO)}.`
      : !serie ? `Sin precio en ${ciudad}`
      : precio === null ? `Sin precio desde ${nombreMes(serie.ultimo)}`
      : `${bs(precio)} ${u.el}`;
    if (!mala && precio !== null && cuanto) nota.append(" ", el("strong", null, `= ${bs(precio * cuanto)}`));
  }

  const faltan = c.faltan.map(({ producto, serie }) => el("li", null, `${producto.nombre}: ${serie ? `el último precio es de ${nombreMes(serie.ultimo)}`
    : datos.todoApartado(producto.slug, estado.ciudad) ? "apartamos todos sus precios en esta ciudad por dudosos" : "la fuente no lo trae en esta ciudad"}.`));
  for (const slug of estado.malas) faltan.push(el("li", null, `${datos.producto(slug).nombre}: la cantidad no es un número válido.`));
  $("faltan").hidden = !faltan.length;
  $("faltan").replaceChildren(el("p", null, "Queda fuera de la suma:"), el("ul", null, faltan));

  if (c.total === null) {
    const vacia = !c.pedidos.length;
    $("cartel-total").replaceChildren(
      el("p", { class: "cartel-nombre" }, vacia ? "Canasta vacía" : "Sin total"),
      el("p", { class: "cartel-pie" }, vacia ? "Agrega un producto para ver cuánto cuesta." : `Ningún producto elegido tiene precio reciente en ${ciudad}.`));
    $("total-fijo").textContent = vacia ? "Canasta vacía" : "Sin total";
    $("cambios-canasta").replaceChildren();
    poner("nota-canasta", "");
    dibujar("grafico-canasta", null);
    return;
  }

  $("cartel-total").replaceChildren(
    el("p", { class: "cartel-nombre" }, faltan.length ? "Total, sin lo que falta" : "Total del mes"),
    precioPintado(bs(c.total)),
    el("p", { class: "cartel-pie" }, `en ${ciudad}, `, el("strong", null, nombreMes(c.mes))));
  $("total-fijo").replaceChildren(el("span", null, `Total en ${ciudad}`), el("strong", null, bs(c.total)));

  const puntos = referencias(c.linea, c.mes);
  $("cambios-canasta").replaceChildren(...puntos.map((r) => {
    if (r.mes !== null) return filaCambio(r.titulo, r.mes, c.linea.en(r.mes), c.total);
    const mes = r.clave === "anio" ? c.mes - 12 : 2020 * 12 + (c.mes % 12);
    const sin = c.suman.filter((p) => p.serie.en(mes) === null).map((p) => enFrase(p.producto.nombre));
    return filaSinCambio(r.titulo, sin.length ? `No se puede comparar: falta el precio de ${enLista(sin)}` : "No hay precios para comparar");
  }));

  const ultimoEnEntrar = c.suman.reduce((a, b) => (b.serie.primero > a.serie.primero ? b : a));
  dibujar("grafico-canasta", c.linea, { titulo: `Costo de la canasta en ${ciudad}`, marcas: puntos.map((r) => r.mes).filter((m) => m !== null) });
  poner("nota-canasta", `La línea suma las mismas cantidades en cada mes y se corta cuando falta algún precio. Empieza en ${nombreMes(c.linea.desde)}` +
    (c.suman.length > 1 && ultimoEnEntrar.serie.primero === c.linea.desde ? `, cuando aparece el primer precio de ${enFrase(ultimoEnEntrar.producto.nombre)}.` : "."));
}

/* ---------- Lo que la fuente tenia mal ---------- */

/** La prueba de la limpieza: dos barras a la misma escala, una con lo que habia y otra con lo que se publica. */
function pintarComprobacion(c) {
  const claves = ["comparados", "mal_en_la_fuente", "publicados", "bien_publicados"];
  const sirve = claves.every((k) => Number.isFinite(c?.[k])) && c.comparados > 0 && c.publicados > 0;
  $("comprobacion").hidden = !sirve;
  if (!sirve) return;
  const barra = (titulo, total, mal) => {
    const bien = total - mal, tira = el("span", { class: "prueba-barra", "aria-hidden": "true" });
    for (const [clase, cuantos] of [["bien", bien], ["mal", mal]]) {
      if (!cuantos) continue;
      const parte = el("i", { class: clase });
      parte.style.width = `${(cuantos / c.comparados) * 100}%`;
      tira.append(parte);
    }
    return el("li", null, el("strong", null, titulo), tira,
      el("span", { class: "prueba-texto" }, el("span", null, `${numero(bien)} con la unidad correcta`),
        el("span", { class: "prueba-mal" }, mal ? `${numero(mal)} mal` : "ninguno mal")));
  };
  const mal = c.publicados - c.bien_publicados;
  $("comprobacion").replaceChildren(
    el("p", { class: "prueba-frase" }, `De ${numero(c.comparados)} precios que se pueden comprobar, la base tenía mal la unidad en ${numero(c.mal_en_la_fuente)}.`),
    el("p", null, `Son los que repiten el número que publicó el INE o la FAO, que sí dicen por qué cantidad es cada precio. De ese grupo publicamos ${numero(c.publicados)}, ${mal ? `con ${numero(mal)} todavía mal` : "todos con la unidad correcta"}. Los demás no se pueden comprobar así.`),
    el("ul", null, barra("Como venía en la base", c.comparados, c.mal_en_la_fuente), barra("Como se publica aquí", c.publicados, mal)));
}

function tablaCaso(e) {
  const meses = Array.isArray(e?.meses) ? e.meses : [];
  if (!meses.length) return null;
  const conOtra = Array.isArray(e.otra) && e.otra.some((v) => v !== null);
  // La marca va en las filas que hay que mirar: "el mismo" si los numeros son iguales; cualquier otra, si no.
  const marca = e.marca || "el mismo", buscaIguales = marca === "el mismo";
  const precio = (v) => (v === null || v === undefined ? "sin dato" : numero(v, 2));
  return el("table", { class: "tabla-caso" },
    el("caption", null, marca === "corregido" ? "Bolivianos: como venían en la base y ya corregidos" : "Precio en bolivianos"),
    el("thead", null, el("tr", null, el("th", { scope: "col" }, "Mes"), el("th", { scope: "col" }, e.etiqueta_fuente || "En la fuente"),
      conOtra && el("th", { scope: "col" }, e.etiqueta_otra || "Otra serie"))),
    el("tbody", null, meses.map((m, i) => {
      const v = e.fuente?.[i] ?? null, otro = conOtra ? e.otra[i] ?? null : null;
      const senal = conOtra && v !== null && otro !== null && (v === otro) === buscaIguales ? marca : "";
      return el("tr", { class: senal && "igual" },
        el("th", { scope: "row" }, nombreMes(aMes(m))),
        el("td", null, el("span", { class: "valor" }, precio(v))),
        conOtra && el("td", null, el("span", { class: "valor" }, precio(otro)), senal && " ", senal && el("span", { class: "mismo" }, senal)));
    })));
}

function pintarErrores() {
  const q = datos.calidad, casos = Array.isArray(q.casos) ? q.casos : [];
  pintarComprobacion(q.comprobacion);
  $("casos").replaceChildren(...(casos.length ? [el("h3", null, "Los casos más raros"),
    ...casos.map((c, i) => el("details", { open: i === 0 && ancha() }, el("summary", null, c.titulo),
      el("div", { class: "caso" }, el("p", null, c.detalle), tablaCaso(c.ejemplo))))] : []));

  const hay = (...claves) => claves.every((k) => Number.isFinite(q[k]));
  poner("nota-cifras", [
    hay("leidos", "publicados", "apartados", "sin_usar") &&
      `De los ${numero(q.leidos)} precios de la base mes a mes, ${numero(q.publicados)} se publican, ${numero(q.apartados)} se apartaron por dudosos y ${numero(q.sin_usar)} no se usan porque son al por mayor o repetidos.`,
    hay("convertidos", "renombrados") && `Entre los publicados, a ${numero(q.convertidos)} les corregimos la unidad y a ${numero(q.renombrados)} el nombre del producto.`,
  ].filter(Boolean).join(" "));
}

/* ---------- De donde salen los datos ---------- */

function pintarFuentes() {
  $("lista-fuentes").replaceChildren(...datos.fuentes.map((f) => {
    const url = abreEnlace(f.url);
    return el("li", null, url ? el("a", { href: url }, f.nombre) : el("strong", null, f.nombre));
  }));
  $("licencias").replaceChildren(...datos.fuentes.filter((f) => f.atribucion || f.licencia).map((f) => el("li", null,
    el("strong", null, f.nombre), f.atribucion && el("p", null, `Atribución: ${f.atribucion}.`), f.licencia && el("p", null, `Licencia: ${f.licencia}.`))));
  const g = String(datos.crudo.generado || "").split("-").map(Number);
  const m = datos.mayorista;
  $("limite-mayor").hidden = !m;
  $("limite-inflacion").hidden = !datos.indicador("ipc");
  poner("fechas", `Lo más nuevo: ${enLista([datos.diario && `al por menor por día, ${nombreDia(datos.diario.hoy)}`, m && `al por mayor, ${nombreDia(m.hoy)}`, `mes a mes, ${nombreMes(datos.ultimoMes)}`].filter(Boolean))}.` +
    (g.length === 3 && g.every(Number.isFinite) ? ` Esta página se armó el ${g[2]} de ${nombreMes(g[0] * 12 + g[1] - 1)}.` : ""));
}

/* ---------- Estado y arranque ---------- */

function pintar() {
  const p = datos.producto(estado.producto), serie = datos.serie(estado.producto, estado.ciudad);
  const sinDatos = (de) => `Sin datos recientes ${de}`;
  $("producto").replaceChildren(...opcionesConRecientes(datos.categorias, (x) => datos.reciente(x.slug, estado.ciudad), sinDatos(`en ${nombreCiudad(estado.ciudad)}`)));
  $("ciudad").replaceChildren(...opcionesConRecientes(new Map([["Ciudades", datos.ciudades]]), (x) => datos.reciente(estado.producto, x.slug), sinDatos(`de ${enFrase(p.nombre)}`)));
  $("producto").value = estado.producto;
  $("ciudad").value = $("ciudad-canasta").value = estado.ciudad;
  $("producto-texto").textContent = p.nombre;
  $("ciudad-texto").textContent = nombreCiudad(estado.ciudad);
  pintarPrecio(p, serie);
  pintarCiudades(p);
  pintarCien(p, serie);
  pintarCanasta();
}

function elegir(cambio) {
  Object.assign(estado, cambio);
  pintar();
  mayorista.seguir(estado.producto, estado.ciudad);
  const cartel = $("cartel");
  cartel.classList.remove("cambia");
  void cartel.offsetWidth; // obliga a empezar de nuevo el vaiven del cartel
  cartel.classList.add("cambia");
  location.hash = `${estado.producto}-en-${estado.ciudad}`;
}

/** De un producto del dia a su historia mensual. La Paz se mide en El Alto, asi que de El Alto se va a La Paz. */
function historiaDe(p, ciudad) {
  const destino = datos.reciente(p.equivalente, ciudad) || ciudad !== "el-alto" ? ciudad : "la-paz";
  if (!p.equivalente || !datos.serie(p.equivalente, destino)) return null;
  return {
    texto: `Ver su historia mes a mes en ${nombreCiudad(destino)}`,
    ir: () => { elegir({ producto: p.equivalente, ciudad: destino }); irA("t-precio"); },
  };
}

/** Marca en el indice la seccion que se esta leyendo. */
function seguirSecciones() {
  const enlaces = [...document.querySelectorAll("#indice a")];
  for (const a of enlaces) a.parentNode.hidden = $(a.dataset.ir).closest("section").hidden;
  const vigia = new IntersectionObserver((avisos) => {
    for (const aviso of avisos.filter((x) => x.isIntersecting)) {
      for (const a of enlaces) {
        const aqui = $(a.dataset.ir).closest("section") === aviso.target;
        if (aqui) a.setAttribute("aria-current", "true");
        else a.removeAttribute("aria-current");
        if (aqui) $("indice").scrollLeft = a.offsetLeft - ($("indice").clientWidth - a.offsetWidth) / 2;
      }
    }
  }, { rootMargin: "-25% 0px -74% 0px" });
  for (const a of enlaces) vigia.observe($(a.dataset.ir).closest("section"));
}

function preparar() {
  $("ciudad-canasta").replaceChildren(...datos.ciudades.map(opcion));

  const [p] = datos.productos;
  const c = datos.ciudades.find((x) => datos.reciente(p.slug, x.slug)) || datos.ciudades.find((x) => datos.serie(p.slug, x.slug));
  const pedido = datos.leerHash(location.hash);
  Object.assign(estado, { producto: p.slug, ciudad: c.slug }, pedido);

  const guardada = canasta.recordar();
  Object.assign(estado, { cantidades: guardada || new Map(), esEjemplo: !guardada, guardada: Boolean(guardada) });

  $("provisional").hidden = !datos.crudo.provisional;
  $("indice").hidden = false;
  $("pagina").hidden = false; // antes de dibujar: los graficos necesitan medir su ancho
  hoy.preparar(datos.diario, pedido?.ciudad, historiaDe);
  for (const id of ["mas-dias", "mas-mayor", "mas-canasta"]) $(id).open = ancha(); // en el celular se abren al pedirlos
  pintar();
  mayorista.preparar(datos.mayorista, estado.producto, estado.ciudad);
  pintarErrores();
  pintarFuentes();

  $("producto").addEventListener("change", (e) => elegir({ producto: e.target.value }));
  $("ciudad").addEventListener("change", (e) => elegir({ ciudad: e.target.value }));
  $("ciudad-canasta").addEventListener("change", (e) => elegir({ ciudad: e.target.value }));
  $("restablecer").addEventListener("click", () => { canasta.olvidar(); ponerCanasta(canasta.canastaEjemplo(datos, estado.ciudad), true); });
  $("vaciar").addEventListener("click", () => {
    estado.guardada = canasta.guardar(new Map());
    ponerCanasta(new Map(), false);
  });
  $("agregar").addEventListener("change", (e) => agregarProducto(e.target.value));
  for (const [id, valor] of [["moneda-epoca", false], ["moneda-hoy", true]]) {
    $(id).addEventListener("click", () => {
      estado.enBolivianosDeHoy = valor;
      pintarPrecio(datos.producto(estado.producto), datos.serie(estado.producto, estado.ciudad));
    });
  }
  seguirSecciones();
  window.addEventListener("hashchange", () => {
    const pedido = datos.leerHash(location.hash);
    if (pedido && (pedido.producto !== estado.producto || pedido.ciudad !== estado.ciudad)) {
      Object.assign(estado, pedido);
      pintar();
      mayorista.seguir(estado.producto, estado.ciudad);
    }
  });
}

async function iniciar() {
  $("reintentar").hidden = true;
  $("estado").classList.remove("falla");
  $("estado-texto").textContent = "Cargando los precios…";
  try {
    datos = await cargar(document.body.dataset.instantanea);
    preparar();
    $("estado").hidden = true;
  } catch (error) {
    console.warn("A como:", error); // para quien programa; a la persona se le dice abajo que hacer
    $("pagina").hidden = $("indice").hidden = true;
    $("estado").classList.add("falla");
    $("estado-texto").textContent = "No se pudieron leer los precios. Revisa tu conexión y vuelve a intentar.";
    $("reintentar").hidden = false;
  }
}

for (const enlace of document.querySelectorAll("[data-ir]")) {
  // Mueve la vista sin tocar la direccion, que guarda el producto y la ciudad.
  enlace.addEventListener("click", (e) => {
    e.preventDefault();
    irA(enlace.dataset.ir);
  });
}
for (const f of ["pregunta", "form-canasta"]) $(f).addEventListener("submit", (e) => e.preventDefault());
$("reintentar").addEventListener("click", iniciar);
iniciar();
