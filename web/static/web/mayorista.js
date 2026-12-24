// La seccion "Al por mayor, dia a dia". Tiene su propio producto y su propia ciudad (El Alto solo existe
// aqui), pero sigue a los de arriba cuando hay un equivalente.
import { $, el, precioPintado } from "./dom.js";
import { bs, diaCorto, enFrase, enLista, mesDelDia, nombreDia, nombreMes, numero, numeroDia, porCategoria, unidadDe } from "./datos.js";
import { barrasCiudades, dibujar, filaCambio, filaSinCambio, opcion, opcionesPorGrupo, poner } from "./piezas.js";

let datos = null;
const estado = { producto: "", ciudad: "" };

const conArticulo = (venta) => `${/^\S*(a|dad)(\s|$)/i.test(venta) ? "la" : "el"} ${venta}`;
// La fuente cobra un quintal en bolivianos enteros. Aqui llega dividido por kilo y con dos decimales,
// asi que al multiplicar de vuelta los centavos ya no son confiables y no se muestran.
const precioVenta = (precio, p) => (p.contenido >= 10 ? `Bs\u00a0${numero(precio * p.contenido)}` : bs(precio * p.contenido));

/** La linea corta del cartel principal. Null si no hay un producto al por mayor que sea el mismo. */
export function lineaCartel(mayorista, producto, ciudad) {
  const p = mayorista?.equivalente(producto.slug), serie = p && mayorista.serie(p.slug, ciudad);
  if (!serie) return null;
  const u = mayorista.ultimo(serie);
  const texto = u.viejo ? `Al por mayor: sin datos nuevos desde ${nombreMes(u.mes)}`
    : `Al por mayor ${u.dia ? `el ${diaCorto(u.dia)}` : `en ${nombreMes(u.mes)}`}: ${bs(u.precio)} ${unidadDe(p).el}`;
  return el("button", { type: "button", class: "cartel-mayor", onclick: () => {
    $("mayor").scrollIntoView({ block: "start" });
    $("t-mayor").focus({ preventScroll: true });
  } }, el("span", null, texto));
}

export function preparar(mayorista, producto, ciudad) {
  datos = mayorista;
  $("mayor").hidden = !datos;
  if (!datos) return;
  $("producto-mayor").replaceChildren(...opcionesPorGrupo(porCategoria(datos.productos)));
  $("ciudad-mayor").replaceChildren(...datos.ciudades.map(opcion));
  estado.producto = datos.productos[0].slug;
  estado.ciudad = datos.ciudades[0].slug;
  $("producto-mayor").addEventListener("change", (e) => { estado.producto = e.target.value; pintar(); });
  $("ciudad-mayor").addEventListener("change", (e) => { estado.ciudad = e.target.value; pintar(); });
  $("pregunta-mayor").addEventListener("submit", (e) => e.preventDefault());
  seguir(producto, ciudad);
}

/** Toma lo elegido arriba si existe al por mayor; si no, deja lo que habia. */
export function seguir(producto, ciudad) {
  if (!datos) return;
  estado.producto = datos.equivalente(producto)?.slug || estado.producto;
  if (datos.ciudades.some((c) => c.slug === ciudad)) estado.ciudad = ciudad;
  pintar();
}

function pintar() {
  const p = datos.producto(estado.producto), ciudad = datos.ciudades.find((c) => c.slug === estado.ciudad);
  const serie = datos.serie(p.slug, ciudad.slug);
  $("producto-mayor").value = p.slug;
  $("ciudad-mayor").value = ciudad.slug;
  $("producto-mayor-texto").textContent = p.nombre;
  $("ciudad-mayor-texto").textContent = ciudad.nombre;
  pintarPlazas(p);

  if (!serie) {
    $("cartel-mayor").replaceChildren(el("p", { class: "cartel-nombre" }, p.nombre), el("p", { class: "cartel-vacio" }, "Sin precio"),
      el("p", { class: "cartel-pie" }, `La fuente no lo trae en ${ciudad.nombre}.`));
    $("cambios-mayor").replaceChildren();
    dibujar("grafico-dias", null);
    dibujar("grafico-mayor", null);
    poner("nota-mayor", "");
    return;
  }

  const u = datos.ultimo(serie), unidad = unidadDe(p);
  $("cartel-mayor").replaceChildren(
    el("p", { class: "cartel-nombre" }, p.nombre),
    precioPintado(precioVenta(u.precio, p)),
    el("p", { class: "carton-venta" }, conArticulo(p.venta)),
    p.contenido !== 1 && el("p", { class: "carton-kilo" }, `${bs(u.precio)} ${unidad.el}`) || "",
    el("p", { class: "cartel-pie" }, `en ${ciudad.nombre}, `, el("strong", null, u.cuando)),
    u.viejo ? el("p", { class: "carton-viejo" }, `Sin datos nuevos desde ${nombreMes(u.mes)}. No es el precio de hoy.`) : "");

  const antes = serie.meses.en(u.mes - 12);
  const titulo = `Promedio de un año antes, por ${unidad.uno}`;
  $("cambios-mayor").replaceChildren(antes === null
    ? filaSinCambio(titulo, `La fuente no trae ${nombreMes(u.mes - 12)}`)
    : filaCambio(titulo, u.mes - 12, antes, u.precio, u.viejo ? `En ${nombreMes(u.mes)},` : "Ahora"));

  if (serie.dias) {
    dibujar("grafico-dias", serie.dias, { titulo: `Día por día en ${nombreMes(u.mes)}, por ${unidad.uno}`, porDia: true });
  } else {
    dibujar("grafico-dias", null);
    $("grafico-dias").append(el("p", { class: "sin-dias" }, `La fuente no trae precios por día de ${enFrase(p.nombre)} en ${ciudad.nombre}. Lo más nuevo es el ${u.cuando}.`));
  }
  dibujar("grafico-mayor", serie.meses.hasta(mesDelDia(datos.hoy) - 1), {
    titulo: `Promedio de cada mes al por mayor en ${ciudad.nombre}, por ${unidad.uno}`, marcas: antes === null ? [] : [u.mes - 12],
  });
  const n = serie.meses.apartados;
  poner("nota-mayor", [
    u.dia && !u.viejo && serie.meses.en(u.mes) !== null && `El promedio de ${nombreMes(u.mes)} va solo hasta el día ${numeroDia(u.dia)}.`,
    n && (n === 1 ? "Apartamos 1 precio dudoso de esta serie." : `Apartamos ${numero(n)} precios dudosos de esta serie.`),
  ].filter(Boolean).join(" "));
}

/** El precio mas nuevo en cada ciudad. Solo compara fechas cercanas: a lo mas una semana de distancia. */
function pintarPlazas(p) {
  const unidad = unidadDe(p);
  const todas = datos.ciudades.map((ciudad) => ({ ciudad, serie: datos.serie(p.slug, ciudad.slug) })).filter((f) => f.serie)
    .map((f) => ({ ...f, u: datos.ultimo(f.serie) }));
  const dias = todas.filter((f) => f.u.dia);
  const tope = Math.max(...dias.map((f) => f.u.dia));
  // Si ninguna ciudad trae dias, se comparan los promedios del mes mas nuevo.
  const mesTope = Math.max(...todas.map((f) => f.u.mes));
  const entran = dias.length ? dias.filter((f) => tope - f.u.dia <= 7) : todas.filter((f) => f.u.mes === mesTope);
  const cuando = dias.length ? nombreDia(tope) : nombreMes(mesTope);
  const viejo = entran[0].u.viejo;

  const filas = entran.map((f) => ({ ciudad: f.ciudad, precio: f.u.precio, detalle: f.u.dia && f.u.dia !== tope ? `del ${diaCorto(f.u.dia)}` : "" }));
  const { barata, cara, seComparan } = barrasCiudades("lista-plazas", filas, estado.ciudad, (slug) => { estado.ciudad = slug; pintar(); });
  $("titulo-plazas").textContent = `${p.nombre} en cada ciudad, ${cuando}`;
  poner("resumen-plazas", (viejo ? `Sin datos nuevos desde ${nombreMes(entran[0].u.mes)}. ` : "") + (seComparan
    ? `Cada ${unidad.uno} cuesta ${bs(cara.precio - barata.precio)} más en ${cara.ciudad.nombre} que en ${barata.ciudad.nombre}.`
    : filas.length > 1 ? "El precio es el mismo en todas." : `Precio por ${unidad.uno}. Solo hay dato de una ciudad.`));

  const atras = todas.filter((f) => !entran.includes(f)).map((f) => `${f.ciudad.nombre} (${f.u.dia ? nombreDia(f.u.dia) : nombreMes(f.u.mes)})`);
  const nunca = datos.ciudades.filter((c) => !datos.serie(p.slug, c.slug)).map((c) => c.nombre);
  poner("nota-plazas", [
    atras.length && `Con un último dato más viejo: ${enLista(atras)}.`,
    nunca.length && `La fuente no lo trae en ${enLista(nunca)}.`,
  ].filter(Boolean).join(" "));
}
