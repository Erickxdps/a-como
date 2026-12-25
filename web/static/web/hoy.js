// La seccion "Hoy en el mercado": lo que cuesta cada cosa al por menor, en la unidad en que se vende.
// Es otra medicion que la mensual, por eso tiene su propia ciudad y nunca entra en el mismo grafico.
import { $, el, flecha } from "./dom.js";
import { anioDe, bs, bsVenta, comparar, conArticulo, diaCorto, diaDeQuienMira, diaEnPalabras, diaSemana, enFrase, enLista, haceUnaSemana, mesDelDia,
  numero, numeroDia, porCategoria, unidadDe, ventaConArticulo } from "./datos.js";
import { poner } from "./piezas.js";

const DIAS_PARA_DECIR_HOY = 4, DIAS_EN_TABLA = 6;
let datos = null, alPedirHistoria = null;
const estado = { ciudad: "", abierto: "" };

/**
 * `historia(producto)` dice a que precio mes a mes lleva un producto ({texto, ir}) o null si no tiene.
 * `preferida` es la ciudad que venia en la direccion; La Paz se mide en El Alto.
 */
export function preparar(diario, preferida, historia) {
  datos = diario;
  alPedirHistoria = historia;
  $("hoy").hidden = !datos;
  if (!datos) return;
  const quiere = preferida === "la-paz" ? "el-alto" : preferida;
  estado.ciudad = (datos.ciudades.find((c) => c.slug === quiere) || datos.ciudades[0]).slug;

  const hace = diaDeQuienMira() - datos.hoy, viejo = hace > DIAS_PARA_DECIR_HOY;
  const otroAnio = anioDe(mesDelDia(datos.hoy)) !== new Date().getFullYear() ? ` de ${anioDe(mesDelDia(datos.hoy))}` : "";
  $("t-hoy").textContent = viejo ? "En el mercado" : "Hoy en el mercado";
  $("fecha-hoy").replaceChildren(viejo ? "Último dato: " : "Precios del ", el("strong", null, diaEnPalabras(datos.hoy) + otroAnio));
  $("nota-hoy").textContent = [
    "Son precios al por menor, por día.",
    datos.ciudades.some((c) => c.slug === "el-alto") && !datos.ciudades.some((c) => c.slug === "la-paz") &&
      "La fuente mide La Paz en los mercados de El Alto, por eso aparece como El Alto.",
  ].filter(Boolean).join(" ");
  $("ciudades-hoy").replaceChildren(...datos.ciudades.map((c) => el("button", {
    type: "button", "data-ciudad": c.slug, onclick: () => { estado.ciudad = c.slug; pintar(); },
  }, c.nombre)));
  pintar();
}

/** Todo lo que hay que saber de un producto en la ciudad elegida. Null si no hay precio ahi. */
function leer(producto) {
  const serie = datos.serie(producto.slug, estado.ciudad);
  if (!serie?.pares.length) return null;
  const [dia, precio] = serie.pares[serie.pares.length - 1];
  const antes = haceUnaSemana(serie.pares);
  return { producto, dia, precio, antes, cambio: antes && comparar(antes[1], precio), razon: antes && precio / antes[1] };
}

function pintar() {
  for (const b of $("ciudades-hoy").children) b.setAttribute("aria-pressed", String(b.dataset.ciudad === estado.ciudad));
  const filas = datos.productos.map(leer).filter(Boolean);
  pintarTitular(filas);
  const grupos = [...porCategoria(filas.map((f) => f.producto))];
  $("tablero").classList.toggle("tablero-de-tres", grupos.length === 3);
  $("tablero").replaceChildren(...grupos.map(([nombre, productos]) => el("div", null,
    el("h3", null, nombre),
    el("ul", null, productos.map((p) => fila(filas.find((f) => f.producto === p)))))));
}

/** El cartel: lo que mas subio y lo que mas bajo en esta ciudad, calculado de los datos. */
function pintarTitular(filas) {
  const conCambio = filas.filter((f) => f.razon).sort((a, b) => b.razon - a.razon);
  const sube = conCambio.find((f) => f.cambio.sentido === "sube"), baja = conCambio.reverse().find((f) => f.cambio.sentido === "baja");
  const monto = (precio, p) => bsVenta(precio, p).replace(/^Bs\s/, "");
  const linea = (f, verbo) => el("p", { class: "titular" }, flecha(f.cambio.sentido),
    el("span", null, `${mayuscula(conArticulo(f.producto.nombre))} ${verbo} de ${monto(f.antes[1], f.producto)} a `, el("strong", null, monto(f.precio, f.producto))));
  if (!conCambio.length) {
    $("titular-hoy").replaceChildren(el("p", { class: "cartel-pie" }, "Todavía no hay precios de hace una semana para comparar."));
    return;
  }
  const desde = Math.min(...conCambio.map((f) => f.antes[0]));
  $("titular-hoy").replaceChildren(
    el("p", { class: "cartel-pie" }, `Lo que más cambió desde el ${diaSemana(desde)} ${numeroDia(desde)}`),
    sube ? linea(sube, "subió") : el("p", { class: "titular" }, "Nada subió de precio"),
    baja ? linea(baja, "bajó") : el("p", { class: "titular" }, "Nada bajó de precio"));
}
const mayuscula = (t) => t.charAt(0).toUpperCase() + t.slice(1);

function fila(f) {
  const p = f.producto, id = `dias-${p.slug}`, abierta = estado.abierto === p.slug;
  const apoyo = [ventaConArticulo(p.venta), p.contenido !== 1 && `${bs(f.precio)} ${unidadDe(p).el}`, f.dia !== datos.hoy && `del ${diaCorto(f.dia)}`];
  const cambio = !f.cambio ? el("span", { class: "hoy-cambio" }, "sin dato de hace una semana")
    : el("span", { class: `hoy-cambio ${f.cambio.sentido}` }, flecha(f.cambio.sentido),
      f.cambio.sentido !== "igual" ? f.cambio.texto : bsVenta(f.antes[1], p) === bsVenta(f.precio, p) ? "igual" : "casi igual");
  const boton = el("button", { type: "button", class: "hoy-fila", id: `fila-${p.slug}`, "aria-expanded": String(abierta), "aria-controls": id, onclick: () => alternar(p) },
    el("span", { class: "hoy-nombre" }, p.nombre), el("span", { class: "hoy-precio" }, bsVenta(f.precio, p)),
    el("span", { class: "hoy-venta" }, apoyo.filter(Boolean).join(" · ")), cambio);
  return el("li", null, boton, el("div", { class: "hoy-detalle", id, hidden: !abierta }, abierta && detalle(p)));
}

/** Abre un producto y cierra el que estaba abierto, sin que la fila tocada se mueva de su lugar. */
function alternar(p) {
  const boton = $(`fila-${p.slug}`), arriba = boton.getBoundingClientRect().top;
  const anterior = estado.abierto;
  estado.abierto = anterior === p.slug ? "" : p.slug;
  for (const slug of new Set([anterior, p.slug])) {
    if (!slug || !$(`fila-${slug}`)) continue;
    const abierta = slug === estado.abierto;
    $(`fila-${slug}`).setAttribute("aria-expanded", String(abierta));
    $(`dias-${slug}`).hidden = !abierta;
    $(`dias-${slug}`).replaceChildren(abierta ? detalle(p) : "");
  }
  window.scrollBy(0, boton.getBoundingClientRect().top - arriba);
}

/** Las ciudades en filas y los ultimos dias en columnas. */
function detalle(p) {
  const series = datos.ciudades.map((ciudad) => ({ ciudad, serie: datos.serie(p.slug, ciudad.slug) })).filter((f) => f.serie?.pares.length);
  const dias = [...new Set(series.flatMap((f) => f.serie.pares.map(([dia]) => dia)))].sort((a, b) => a - b).slice(-DIAS_EN_TABLA);
  const ultimo = dias[dias.length - 1];
  const filas = series.map((f) => ({ ...f, precios: new Map(f.serie.pares) }));
  const deHoy = filas.filter((f) => f.precios.has(ultimo)).map((f) => ({ nombre: f.ciudad.nombre, precio: bsVenta(f.precios.get(ultimo), p), valor: f.precios.get(ultimo) }))
    .sort((a, b) => a.valor - b.valor);
  const baratas = deHoy.filter((f) => f.precio === deHoy[0].precio);
  const frase = deHoy.length < 2 ? "" : baratas.length === deHoy.length ? `El ${diaCorto(ultimo)} cuesta lo mismo en todas.`
    : `El ${diaCorto(ultimo)} está más barato en ${enLista(baratas.map((f) => f.nombre))}.`;
  const historia = alPedirHistoria(p, estado.ciudad);
  return el("div", null,
    frase && el("p", null, frase),
    el("table", { class: `tabla-hoy${deHoy.some((f) => f.valor * p.contenido >= 100) ? " larga" : ""}` },
      el("caption", null, `Bolivianos por ${p.venta}`),
      el("thead", null, el("tr", null, el("th", { scope: "col" }, "Ciudad"),
        dias.map((d) => el("th", { scope: "col" }, el("abbr", { title: diaEnPalabras(d) }, diaSemana(d).slice(0, 3)), ` ${numeroDia(d)}`)))),
      el("tbody", null, filas.map((f) => el("tr", { class: f.ciudad.slug === estado.ciudad && "elegida" },
        el("th", { scope: "row" }, f.ciudad.nombre),
        dias.map((d) => el("td", null, f.precios.has(d) ? numero(Math.round(f.precios.get(d) * p.contenido * 100 + 1e-6) / 100, 2) : "–")))))),
    historia && el("button", { type: "button", class: "boton", onclick: historia.ir }, historia.texto));
}
