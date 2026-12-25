// Fabrica de elementos. Los textos entran siempre como nodos de texto, nunca como HTML.

export const $ = (id) => document.getElementById(id);

function crear(nodo, atributos, hijos) {
  for (const [clave, valor] of Object.entries(atributos || {})) {
    if (valor === null || valor === undefined || valor === false) continue;
    if (clave.startsWith("on")) nodo.addEventListener(clave.slice(2), valor);
    else nodo.setAttribute(clave, valor === true ? "" : valor);
  }
  nodo.append(...hijos.flat().filter((h) => h !== null && h !== undefined && h !== false));
  return nodo;
}

export const el = (etiqueta, atributos, ...hijos) => crear(document.createElement(etiqueta), atributos, hijos);
export const svg = (etiqueta, atributos, ...hijos) =>
  crear(document.createElementNS("http://www.w3.org/2000/svg", etiqueta), atributos, hijos);

/** El precio pintado: entero grande y centavos levantados. El lector de pantalla oye "Bs 18,43". */
export function precioPintado(texto) {
  const [entero, centavos] = texto.replace(/^Bs\s/, "").split(","); // sin centavos si es un precio redondo
  return el("p", { class: `pintado pintado-${entero.length}` },
    el("span", { class: "solo-lector" }, texto),
    el("span", { class: "pintado-bs", "aria-hidden": "true" }, "Bs"),
    el("span", { class: "pintado-entero", "aria-hidden": "true" }, entero, centavos && el("span", { class: "pintado-coma" }, ",")),
    centavos && el("span", { class: "pintado-centavos", "aria-hidden": "true" }, centavos));
}

/** Triangulo hacia arriba o hacia abajo: el sentido se ve sin depender del color. */
export function flecha(sentido) {
  const forma = { sube: "M6 1l5 9H1z", baja: "M6 11L1 2h10z", igual: "M1 4h10v4H1z" }[sentido];
  return svg("svg", { class: "flecha", viewBox: "0 0 12 12", "aria-hidden": "true" }, svg("path", { d: forma }));
}

export function abreEnlace(url) {
  return /^https?:\/\//i.test(String(url)) ? url : null;
}

/** Lleva la vista y el foco a un titulo o a un control, sin tocar la direccion. */
export function irA(id) {
  const destino = $(id);
  destino.scrollIntoView({ block: destino.matches("select") ? "center" : "start" });
  destino.focus({ preventScroll: true });
}
