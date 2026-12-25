// Grafico de linea en SVG. Se dibuja a la medida real de la pantalla, por eso el texto no se encoge.
import { el, svg } from "./dom.js";
import { NOMBRES_MES, anioDe, bs, enLista, nombreDia, nombreMes, numero, numeroDia } from "./datos.js";

/** Un paso redondo (1, 2 o 5 por una potencia de diez) que deje unas cuatro rayas. */
export function pasoRedondo(maximo, rayas = 4) {
  const bruto = maximo / rayas;
  const base = 10 ** Math.floor(Math.log10(bruto));
  return [1, 2, 5, 10].map((n) => n * base).find((p) => p >= bruto);
}

/** Parte la serie en tramos seguidos. Cada null corta: la linea nunca cruza un hueco. */
export function tramos(valores) {
  const conDato = [], huecos = [];
  valores.forEach((v, i) => {
    const grupo = v === null ? huecos : conDato;
    const ultimo = grupo[grupo.length - 1];
    if (ultimo && ultimo.hasta === i - 1) ultimo.hasta = i;
    else grupo.push({ desde: i, hasta: i });
  });
  return { conDato, huecos };
}

function tablaDias(serie, titulo) {
  return el("table", { class: "tabla-dias" },
    el("caption", null, `${titulo}, en bolivianos`),
    el("thead", null, el("tr", null, el("th", { scope: "col" }, "Día"), el("th", { scope: "col" }, "Precio"))),
    el("tbody", null, serie.valores.map((v, i) => v !== null && el("tr", null,
      el("th", { scope: "row" }, nombreDia(serie.desde + i)), el("td", null, numero(v, 2))))));
}

function tablaMeses(serie, titulo) {
  const primero = anioDe(serie.desde), ultimo = anioDe(serie.desde + serie.valores.length - 1);
  const filas = [];
  for (let a = ultimo; a >= primero; a--) {
    filas.push(el("tr", null, el("th", { scope: "row" }, String(a)),
      NOMBRES_MES.map((_, m) => {
        const v = serie.en(a * 12 + m);
        return el("td", null, v === null ? el("span", { "aria-label": "sin dato" }, "–") : numero(v, 2));
      })));
  }
  return el("div", { class: "tabla-marco", tabindex: "0", role: "region", "aria-label": `Tabla: ${titulo}` },
    el("table", { class: "tabla-meses" },
      el("caption", null, `${titulo}, en bolivianos`),
      el("thead", null, el("tr", null, el("th", { scope: "col" }, "Año"), NOMBRES_MES.map((m) => el("th", { scope: "col" }, m)))),
      el("tbody", null, filas)));
}

/**
 * Dibuja `serie` dentro de `caja` y devuelve una funcion para soltar el observador de tamano.
 * opciones: titulo (texto), marcas (meses que se senalan con un anillo) y porDia: la serie va dia por dia
 * y se dibuja con columnas bajas, porque entre un dia de mercado y otro no hay nada que unir.
 */
export function graficoLinea(caja, serie, { titulo, marcas = [], porDia = false }) {
  const nombre = porDia ? nombreDia : nombreMes, que = porDia ? "día" : "mes";
  const MARGEN = { arriba: 62, derecha: 12, abajo: 26, izquierda: 40 };
  const { valores, desde } = serie;
  const { conDato, huecos } = tramos(valores);
  const fin = valores.length - 1;
  const reposo = serie.ultimo - desde;
  let maximo = reposo, minimo = reposo;
  valores.forEach((v, i) => {
    if (v === null) return;
    if (v > valores[maximo]) maximo = i;
    if (v < valores[minimo]) minimo = i;
  });
  const paso = pasoRedondo(valores[maximo]);
  const rotulo = (v) => numero(v, paso < 1 ? (paso < 0.1 ? 2 : 1) : 0);
  const techo = Math.ceil(valores[maximo] / paso) * paso;
  MARGEN.izquierda = Math.max(40, rotulo(techo).length * 7 + 14); // que quepa "200.000"
  const leer = (i) => `${nombre(desde + i)}: ${valores[i] === null ? "sin dato" : bs(valores[i])}`;

  let elegido = reposo, ancho = 0, x, y, base, guia, punto;
  const etiqueta = el("div", { class: "etiqueta", "aria-hidden": "true" });
  const dibujo = svg("svg", {
    class: "dibujo", tabindex: "0", role: "slider", "aria-label": `${titulo}. Usa las flechas para leer cada ${que}`,
    "aria-valuemin": 0, "aria-valuemax": fin,
  });
  const encabezado = el("div", { class: "grafico-cabeza" }, el("h3", null, titulo),
    el("p", null, `Toca el gráfico para leer cada ${que}.${marcas.length ? ` ${marcas.length > 1 ? "Los anillos marcan" : "El anillo marca"} ${enLista([...marcas].sort().map(nombreMes))}.` : ""}`));
  const resumen = el("p", { class: "solo-lector" },
    `${titulo}. Desde ${leer(serie.primero - desde)}, hasta ${leer(reposo)}. ` +
    `El más bajo, ${leer(minimo)}. El más alto, ${leer(maximo)}.` +
    (huecos.length ? ` Hay ${huecos.reduce((s, h) => s + h.hasta - h.desde + 1, 0)} ${porDia ? "días" : "meses"} sin dato.` : ""));
  const cuerpo = el("details", { class: "ver-tabla" }, el("summary", null, `Ver todos los ${porDia ? "días" : "meses"} en una tabla`));
  cuerpo.addEventListener("toggle", () => {
    if (cuerpo.open && cuerpo.children.length === 1) cuerpo.append((porDia ? tablaDias : tablaMeses)(serie, titulo));
  });
  const marco = el("div", { class: "marco-dibujo" }, dibujo, etiqueta);
  caja.replaceChildren(encabezado, marco, resumen, cuerpo);

  function elegir(i) {
    elegido = Math.max(0, Math.min(fin, i));
    const v = valores[elegido];
    dibujo.setAttribute("aria-valuenow", elegido);
    dibujo.setAttribute("aria-valuetext", leer(elegido));
    etiqueta.classList.toggle("vacia", v === null);
    etiqueta.replaceChildren(
      el("strong", null, v === null ? "sin dato" : bs(v)), el("span", null, nombre(desde + elegido)));
    const px = x(elegido);
    guia.setAttribute("x1", px);
    guia.setAttribute("x2", px);
    guia.setAttribute("y2", v === null ? base : y(v));
    punto.setAttribute("visibility", v === null ? "hidden" : "visible");
    if (v !== null) { punto.setAttribute("cx", px); punto.setAttribute("cy", y(v)); }
    const medio = etiqueta.offsetWidth / 2;
    etiqueta.style.left = `${Math.max(medio, Math.min(ancho - medio, px))}px`;
  }

  function pintar() {
    ancho = marco.clientWidth;
    if (!ancho) return;
    const alto = porDia ? 210 : ancho < 520 ? 245 : 400;
    const util = ancho - MARGEN.izquierda - MARGEN.derecha;
    base = alto - MARGEN.abajo;
    // Las columnas ocupan una casilla; los puntos de una linea van de borde a borde.
    x = (i) => MARGEN.izquierda + (porDia ? ((i + 0.5) / (fin + 1)) * util : fin ? (i / fin) * util : util / 2);
    y = (v) => base - (v / techo) * (base - MARGEN.arriba);
    const mitad = porDia ? util / (fin + 1) / 2 : fin ? util / fin / 2 : 0;
    const partes = [];

    if (!porDia) for (const h of huecos) {
      const x0 = x(h.desde) - mitad, largo = x(h.hasta) + mitad - x0;
      partes.push(svg("rect", { class: "hueco", x: x0, y: MARGEN.arriba, width: largo, height: base - MARGEN.arriba }));
      if (largo > 62) partes.push(svg("text", { class: "texto-hueco", x: x0 + largo / 2, y: base - 12, "text-anchor": "middle" }, "sin dato"));
    }
    for (let n = 0; n * paso <= techo + paso / 100; n++) {
      const v = n * paso;
      partes.push(svg("line", { class: n ? "raya" : "raya raya-base", x1: MARGEN.izquierda, x2: ancho - MARGEN.derecha, y1: y(v), y2: y(v) }));
      partes.push(svg("text", { class: "eje", x: MARGEN.izquierda - 8, y: y(v) + 4, "text-anchor": "end" }, rotulo(v)));
    }
    if (porDia) for (let i = 0; i <= fin; i++) {
      const ancha = Math.min(24, mitad * 2 - 4), px = x(i), v = valores[i];
      if (mitad * 2 >= 20 || i % 3 === 0) partes.push(svg("text", { class: "eje", x: px, y: base + 19, "text-anchor": "middle" }, String(numeroDia(desde + i))));
      if (v !== null) partes.push(svg("path", { class: "columna", d: `M${px - ancha / 2} ${base}V${y(v) + 3}q0 -3 3 -3h${ancha - 6}q3 0 3 3V${base}Z` }));
    }
    const anios = (fin + 1) / 12, cada = [1, 2, 3, 5, 10].find((c) => (util / anios) * c >= 46) || 10;
    if (!porDia) for (let a = Math.ceil(desde / 12); a * 12 <= desde + fin; a++) {
      const px = x(a * 12 - desde);
      if (a % cada || px > ancho - 26) continue;
      partes.push(svg("line", { class: "raya", x1: px, x2: px, y1: base, y2: base + 5 }));
      partes.push(svg("text", { class: "eje", x: px, y: base + 19, "text-anchor": "middle" }, String(a)));
    }
    if (!porDia) for (const t of conDato) {
      if (t.desde === t.hasta) {
        partes.push(svg("circle", { class: "suelto", cx: x(t.desde), cy: y(valores[t.desde]), r: 2.5 }));
        continue;
      }
      let d = "";
      for (let i = t.desde; i <= t.hasta; i++) d += `${i === t.desde ? "M" : "L"}${x(i).toFixed(1)} ${y(valores[i]).toFixed(1)}`;
      partes.push(svg("path", { class: "relleno", d: `${d}L${x(t.hasta).toFixed(1)} ${base}L${x(t.desde).toFixed(1)} ${base}Z` }));
      partes.push(svg("path", { class: "linea", d }));
    }
    for (const m of marcas) {
      const v = serie.en(m);
      if (v !== null) partes.push(svg("circle", { class: "anillo", cx: x(m - desde), cy: y(v), r: 4.5 }));
    }
    guia = svg("line", { class: "guia", y1: MARGEN.arriba - 10 });
    punto = svg("circle", { class: "punto", r: 6 });
    dibujo.setAttribute("viewBox", `0 0 ${ancho} ${alto}`);
    dibujo.setAttribute("height", alto);
    dibujo.replaceChildren(...partes, guia, punto);
    elegir(elegido);
  }

  const desdePuntero = (e) => {
    const px = e.clientX - dibujo.getBoundingClientRect().left - MARGEN.izquierda;
    const parte = px / (ancho - MARGEN.izquierda - MARGEN.derecha);
    elegir(porDia ? Math.floor(parte * (fin + 1)) : Math.round(parte * fin));
  };
  dibujo.addEventListener("pointerdown", desdePuntero);
  dibujo.addEventListener("pointermove", desdePuntero);
  dibujo.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") elegir(reposo); });
  dibujo.addEventListener("keydown", (e) => {
    const salto = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 12, PageDown: -12 }[e.key];
    if (salto) elegir(elegido + salto);
    else if (e.key === "Home") elegir(0);
    else if (e.key === "End") elegir(fin);
    else return;
    e.preventDefault();
  });

  const vigia = new ResizeObserver(() => { if (marco.clientWidth !== ancho) pintar(); });
  vigia.observe(marco);
  pintar();
  document.fonts?.ready.then(() => { if (dibujo.isConnected && ancho) elegir(elegido); });
  return () => vigia.disconnect();
}
