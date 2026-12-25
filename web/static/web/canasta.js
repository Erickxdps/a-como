// Las cuentas de "Mi canasta". Sin pantalla: recibe cantidades y devuelve numeros o explicaciones.
import { Serie } from "./datos.js";

const LUGAR = "a-como:canasta";
export const MAXIMO = 9999;

// Cantidades del ejemplo. Se buscan por el comienzo del nombre corto porque hay varios arroces o fideos.
const EJEMPLO = [["pollo", 4], ["huevo", 60], ["pan", 150], ["arroz", 5], ["papa", 10]];

/** Solo entra lo que tiene precio reciente en la ciudad; entre varios parecidos, el que se consigue en mas ciudades. */
export function canastaEjemplo(datos, ciudad) {
  const cantidades = new Map();
  const ciudades = (p) => datos.ciudades.filter((c) => datos.reciente(p.slug, c.slug)).length;
  for (const [comienzo, cuanto] of EJEMPLO) {
    const [mejor] = datos.productos
      .filter((p) => (p.slug === comienzo || p.slug.startsWith(`${comienzo}-`)) && datos.reciente(p.slug, ciudad))
      .sort((a, b) => ciudades(b) - ciudades(a));
    if (mejor) cantidades.set(mejor.slug, cuanto);
  }
  return cantidades;
}

/** "2,5" -> 2.5; vacio -> 0; lo que no sirve -> null. */
export function leerCantidad(texto) {
  const limpio = String(texto).trim().replace(",", ".");
  if (limpio === "") return 0;
  if (!/^\d*\.?\d+$|^\d+\.$/.test(limpio)) return null;
  const valor = Number(limpio);
  return valor <= MAXIMO ? valor : null;
}

export function guardar(cantidades) {
  try {
    localStorage.setItem(LUGAR, JSON.stringify(Object.fromEntries(cantidades)));
    return true;
  } catch { return false; }
}
export function recordar() {
  try {
    const guardado = JSON.parse(localStorage.getItem(LUGAR));
    if (!guardado || typeof guardado !== "object" || Array.isArray(guardado)) return null;
    return new Map(Object.entries(guardado).filter(([, v]) => leerCantidad(v) > 0).map(([k, v]) => [k, Number(v)]));
  } catch { return null; }
}
export function olvidar() {
  try { localStorage.removeItem(LUGAR); } catch { /* sin almacenamiento no hay nada que borrar */ }
}

/**
 * Suma la canasta en una ciudad.
 * El mes de la cuenta es el que tiene mas productos con precio entre los ultimos seis; si empatan, el mas nuevo.
 * Lo que no tiene precio ese mes va a `faltan` y queda fuera de toda la cuenta, tambien del pasado:
 * asi "ahora" y "antes" siempre suman los mismos productos.
 */
export function cuenta(datos, ciudad, cantidades) {
  const pedidos = datos.productos
    .filter((p) => cantidades.get(p.slug) > 0)
    .map((p) => ({ producto: p, cuanto: cantidades.get(p.slug), serie: datos.serie(p.slug, ciudad) }));
  const conPrecio = (mes) => pedidos.filter((p) => p.serie && p.serie.en(mes) !== null);
  let mes = datos.ultimoMes;
  for (let m = mes - 1; m > datos.ultimoMes - 6; m--) if (conPrecio(m).length > conPrecio(mes).length) mes = m;

  const suman = conPrecio(mes);
  const faltan = pedidos.filter((p) => !suman.includes(p));
  if (!suman.length) return { pedidos, suman, faltan, mes, total: null, linea: null };

  const inicio = Math.min(...suman.map((p) => p.serie.primero));
  const totales = [];
  for (let m = inicio; m <= mes; m++) {
    const partes = suman.map((p) => p.serie.en(m));
    totales.push(partes.includes(null) ? null : partes.reduce((s, v, i) => s + v * suman[i].cuanto, 0));
  }
  const vacios = totales.findIndex((v) => v !== null);
  const linea = new Serie(inicio + vacios, totales.slice(vacios));
  return { pedidos, suman, faltan, mes, total: linea.en(mes), linea };
}
