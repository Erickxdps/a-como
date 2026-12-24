// Piezas que usan varias secciones de la pagina.
import { $, el, flecha } from "./dom.js";
import { bs, comparar, nombreMes } from "./datos.js";
import { graficoLinea } from "./grafico.js";

export const poner = (id, texto) => { $(id).textContent = texto; $(id).hidden = !texto; };

const soltar = {}; // un observador de tamano por grafico, para no dejar huerfanos al redibujar
export function dibujar(id, serie, opciones) {
  soltar[id]?.();
  soltar[id] = serie ? graficoLinea($(id), serie, opciones) : null;
  if (!serie) $(id).replaceChildren();
}

/** "Un año antes: Bs 23,45. Ahora 21 % menos". `cuando` cambia el "Ahora" si el ultimo dato es viejo. */
export function filaCambio(titulo, mes, antes, ahora, cuando = "Ahora") {
  const c = comparar(antes, ahora);
  return el("div", null,
    el("dt", null, titulo),
    el("dd", { class: "cambio-precio" }, bs(antes), " ", el("small", null, nombreMes(mes))),
    el("dd", { class: `cambio-sentido ${c.sentido}` }, flecha(c.sentido), `${cuando} ${c.texto}`));
}
export const filaSinCambio = (titulo, texto) => el("div", null, el("dt", null, titulo), el("dd", { class: "cambio-nada" }, texto));

/** Lista de ciudades ordenada de la mas barata a la mas cara. Cada fila es un boton que elige la ciudad. */
export function barrasCiudades(id, filas, elegida, alElegir) {
  const enfocada = $(id).contains(document.activeElement) ? document.activeElement.dataset.ciudad : null;
  filas.sort((a, b) => a.precio - b.precio);
  const barata = filas[0], cara = filas[filas.length - 1];
  const seComparan = filas.length > 1 && barata.precio !== cara.precio;
  $(id).replaceChildren(...filas.map((f) => {
    const aqui = f.ciudad.slug === elegida;
    const extremo = !seComparan ? "" : f === barata ? "La más barata" : f === cara ? "La más cara" : "";
    const barra = el("span", { class: "barra" });
    barra.style.width = `${(f.precio / cara.precio) * 100}%`;
    return el("li", null, el("button", {
      type: "button", "data-ciudad": f.ciudad.slug, "aria-pressed": String(aqui), class: "fila-ciudad", onclick: () => alElegir(f.ciudad.slug),
    },
    el("span", { class: "fila-nombre" }, f.ciudad.nombre,
      [aqui && "Tu ciudad elegida", extremo, f.detalle].filter(Boolean).map((t) => el("small", null, t))),
    el("span", { class: "riel", "aria-hidden": "true" }, barra),
    el("span", { class: "fila-precio" }, bs(f.precio))));
  }));
  if (enfocada) $(id).querySelector(`[data-ciudad="${CSS.escape(enfocada)}"]`)?.focus();
  return { barata, cara, seComparan };
}

export const opcion = (x) => el("option", { value: x.slug }, x.nombre);
export const opcionesPorGrupo = (grupos) => [...grupos].map(([nombre, xs]) => el("optgroup", { label: nombre }, xs.map(opcion)));
