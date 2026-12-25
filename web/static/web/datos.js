// Lee la instantanea y responde preguntas sobre ella. Aqui no se dibuja nada.
// Un mes se guarda como un entero (anio * 12 + mes): asi restar meses es restar numeros
// y ninguna zona horaria puede correr la fecha.

const NOMBRES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

export const aMes = (texto) => {
  const [anio, mes] = String(texto).split("-").map(Number);
  return anio * 12 + mes - 1;
};
export const anioDe = (mes) => Math.floor(mes / 12);
export const nombreMes = (mes) => `${NOMBRES[mes % 12]}\u00a0${anioDe(mes)}`;
export const NOMBRES_MES = NOMBRES;

// Los dias tambien son enteros: dias desde 1970, contados siempre en UTC.
export function aDia(texto) {
  const [anio, mes, dia] = String(texto).split("-").map(Number);
  return Date.UTC(anio, mes - 1, dia) / 864e5;
}
const deDia = (dia) => new Date(dia * 864e5);
export const mesDelDia = (dia) => deDia(dia).getUTCFullYear() * 12 + deDia(dia).getUTCMonth();
export const numeroDia = (dia) => deDia(dia).getUTCDate();
export const diaCorto = (dia) => `${numeroDia(dia)}\u00a0${NOMBRES[mesDelDia(dia) % 12]}`;
const SEMANA = ["jueves", "viernes", "sábado", "domingo", "lunes", "martes", "miércoles"]; // el dia 0 fue jueves
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
export const diaSemana = (dia) => SEMANA[((dia % 7) + 7) % 7];
export const diaEnPalabras = (dia) => `${diaSemana(dia)} ${numeroDia(dia)} de ${MESES[mesDelDia(dia) % 12]}`;
/** El dia de hoy en el reloj de quien mira, con la misma cuenta que los datos. */
export const diaDeQuienMira = (ahora = new Date()) => Date.UTC(ahora.getFullYear(), ahora.getMonth(), ahora.getDate()) / 864e5;
export const nombreDia = (dia) => `${numeroDia(dia)}\u00a0${nombreMes(mesDelDia(dia))}`;

export function numero(valor, decimales = 0) {
  const [entero, resto] = Math.abs(valor).toFixed(decimales).split(".");
  const signo = valor < 0 ? "-" : "";
  return signo + entero.replace(/\B(?=(\d{3})+$)/g, ".") + (resto ? `,${resto}` : "");
}
export const bs = (valor) => `Bs\u00a0${numero(valor, 2)}`;
/** Lo que se paga por la libra, la arroba o el quintal. Un monto grande y redondo va sin centavos: "Bs 390". */
export function bsVenta(precio, producto) {
  const monto = Math.round(precio * producto.contenido * 100 + 1e-6) / 100;
  return monto >= 100 && Number.isInteger(monto) ? `Bs\u00a0${numero(monto)}` : bs(monto);
}
/** "la libra", "las 6 libras", "el maple de 30", "25 unidades". */
export function ventaConArticulo(venta) {
  if (/^\d/.test(venta)) return /^\S+ \S*as(\s|$)/i.test(venta) ? `las ${venta}` : /^\S+ \S*os(\s|$)/i.test(venta) ? `los ${venta}` : venta;
  return `${/^\S*(a|dad)(\s|$)/i.test(venta) ? "la" : "el"} ${venta}`;
}
/** "la pierna de cerdo", "el tomate", "el haba verde". */
export const conArticulo = (nombre) => `${/^\S*a(\s|$)/i.test(nombre) && !/^haba(\s|$)/i.test(nombre) ? "la" : "el"} ${enFrase(nombre)}`;
// Cantidades: un decimal solo cuando dice algo (5,4 kilos, pero 120 panes).
export const cantidad = (valor) => numero(valor, valor < 100 && Math.round(valor * 10) % 10 ? 1 : 0);

const UNIDADES = {
  kg: { el: "el kilo", uno: "kilo", varios: "kilos", corta: "kg" },
  l: { el: "el litro", uno: "litro", varios: "litros", corta: "l" },
  unidad: { el: "la unidad", uno: "unidad", varios: "unidades", corta: "unid." },
};
export const unidadDe = (producto) =>
  UNIDADES[producto.unidad] || { el: producto.unidad, uno: producto.unidad, varios: producto.unidad, corta: producto.unidad };

export const enFrase = (nombre) => nombre.charAt(0).toLowerCase() + nombre.slice(1);

export function enLista(partes) {
  if (partes.length < 2) return partes.join("");
  const ultima = partes[partes.length - 1];
  return `${partes.slice(0, -1).join(", ")} ${/^h?i(?!e)/i.test(ultima) ? "e" : "y"} ${ultima}`;
}

export function comparar(antes, ahora) {
  const cambio = Math.round((ahora / antes - 1) * 100);
  const porcentaje = `${numero(Math.abs(cambio))}\u00a0%`;
  if (cambio === 0) return { sentido: "igual", porcentaje, texto: "casi lo mismo", verbo: "Casi igual" };
  return cambio > 0
    ? { sentido: "sube", porcentaje, texto: `${porcentaje} más`, verbo: `Subió ${porcentaje}` }
    : { sentido: "baja", porcentaje, texto: `${porcentaje} menos`, verbo: `Bajó ${porcentaje}` };
}

/** Una fila de valores mensuales que empieza en `desde`. Lo que falta es null. */
export class Serie {
  constructor(desde, valores, extra = {}) {
    this.desde = desde;
    this.valores = valores;
    this.apartados = extra.apartados || 0;
    this.convertidos = extra.convertidos || 0;
    this.renombrados = extra.renombrados || 0;
    this.fuenteHasta = extra.fuenteHasta ?? null; // el ultimo mes que trae la fuente, aunque lo hayamos apartado
  }
  en(mes) {
    return this.valores[mes - this.desde] ?? null;
  }
  get primero() {
    const i = this.valores.findIndex((v) => v !== null);
    return i < 0 ? null : this.desde + i;
  }
  get ultimo() {
    for (let i = this.valores.length - 1; i >= 0; i--) if (this.valores[i] !== null) return this.desde + i;
    return null;
  }
  /** La misma serie estirada con null hasta `mes`, para que el final sin datos tambien se vea. */
  hasta(mes) {
    const faltan = Math.max(0, mes - this.desde - this.valores.length + 1);
    return new Serie(this.desde, [...this.valores, ...Array(faltan).fill(null)], this);
  }
  /** El mes con dato mas cercano a `mes`, sin salir de [desde, hasta]. */
  cercano(mes, desde, hasta) {
    for (let d = 0; d <= hasta - desde; d++) {
      for (const m of [mes - d, mes + d]) if (m >= desde && m <= hasta && this.en(m) !== null) return m;
    }
    return null;
  }
}

/**
 * La serie llevada a bolivianos del mes `base`: precio x indice[base] / indice[mes].
 * Los meses que no tienen indice quedan sin dato.
 */
export function descontarInflacion(serie, ipc, base) {
  const valores = serie.valores.map((v, i) => {
    const indice = ipc.en(serie.desde + i);
    return v === null || !indice ? null : (v * ipc.en(base)) / indice;
  });
  const vacios = valores.findIndex((v) => v !== null);
  return vacios < 0 ? null : new Serie(serie.desde + vacios, valores.slice(vacios), serie);
}

/** Los dos puntos de comparacion que usa toda la pagina: un anio antes y el mismo mes de 2020. */
export function referencias(serie, mes) {
  const lista = [];
  const antes = serie.cercano(mes - 12, mes - 14, mes - 10);
  lista.push({ clave: "anio", titulo: "Un año antes", mes: antes });
  if (anioDe(mes) > 2021) {
    const enero = 2020 * 12;
    lista.push({ clave: "2020", titulo: "En 2020", mes: serie.cercano(enero + (mes % 12), enero, enero + 11) });
  }
  return lista;
}

const lista = (valor) => (Array.isArray(valor) ? valor : []);

export async function cargar(url) {
  const respuesta = await fetch(url);
  if (!respuesta.ok) throw new Error(`respuesta ${respuesta.status}`);
  return new Datos(await respuesta.json());
}

export function porCategoria(productos) {
  const grupos = new Map();
  for (const p of productos) {
    const nombre = p.categoria || "Otros";
    if (!grupos.has(nombre)) grupos.set(nombre, []);
    grupos.get(nombre).push(p);
  }
  return grupos;
}

const DIAS_PARA_VIEJO = 45;

/** Precios por dia (al por mayor o al por menor) y su promedio mensual, si ya hay uno. */
export class Diarios {
  constructor(crudo, ciudades) {
    this.hoy = aDia(crudo.ultimo_dia);
    this.series = new Map();
    for (const s of lista(crudo.series)) {
      const meses = s.desde ? new Serie(aMes(s.desde), lista(s.meses), s) : new Serie(0, [], s);
      const pares = lista(s.dias).map(([dia, precio]) => [aDia(dia), precio]).sort((a, b) => a[0] - b[0]);
      if (!pares.length && meses.ultimo === null) continue;
      let dias = null;
      if (pares.length) {
        const fin = pares[pares.length - 1][0], uno = fin - numeroDia(fin) + 1;
        const desde = Math.min(pares[0][0], uno); // desde el dia 1 del mes o antes, si hay
        const valores = Array(pares[pares.length - 1][0] - desde + 1).fill(null);
        for (const [dia, precio] of pares) valores[dia - desde] = precio;
        dias = new Serie(desde, valores);
      }
      this.series.set(`${s.producto}|${s.ciudad}`, { producto: s.producto, ciudad: s.ciudad, meses, dias, pares });
    }
    const hay = (campo, slug) => [...this.series.values()].some((s) => s[campo] === slug);
    this.productos = lista(crudo.productos).filter((p) => hay("producto", p.slug));
    this.ciudades = ciudades.filter((c) => hay("ciudad", c.slug));
  }
  producto(slug) { return this.productos.find((p) => p.slug === slug); }
  equivalente(slug) { return this.productos.find((p) => p.equivalente === slug) || null; }
  serie(producto, ciudad) { return this.series.get(`${producto}|${ciudad}`) || null; }

  /** El precio mas nuevo de una serie: el de su ultimo dia o, si no trae dias, el promedio de su ultimo mes. */
  ultimo(serie) {
    const { dias, meses } = serie;
    if (dias) {
      const dia = dias.ultimo;
      return { precio: dias.en(dia), mes: mesDelDia(dia), dia, cuando: nombreDia(dia), viejo: this.hoy - dia > DIAS_PARA_VIEJO };
    }
    const mes = meses.ultimo;
    const finDeMes = Date.UTC(anioDe(mes), (mes % 12) + 1, 0) / 864e5;
    return { precio: meses.en(mes), mes, dia: null, cuando: `promedio de ${nombreMes(mes)}`, viejo: this.hoy - finDeMes > DIAS_PARA_VIEJO };
  }
}

/**
 * El precio de hace una semana: el dia mas viejo entre 5 y 9 dias antes del ultimo.
 * Si no hay ninguno devuelve null, y entonces no se dice cuanto cambio.
 */
export function haceUnaSemana(pares) {
  const ultimo = pares[pares.length - 1][0];
  return pares.find(([dia]) => ultimo - dia >= 5 && ultimo - dia <= 9) || null;
}

function diarios(parte, crudo) {
  const d = parte ? new Diarios(parte, lista(crudo.ciudades)) : null;
  return d?.productos.length ? d : null;
}

const MESES_RECIENTES = 6;

export class Datos {
  constructor(crudo) {
    this.crudo = crudo;
    this.series = new Map();
    this.apartadas = new Set(); // la fuente las trae, pero no quedo ningun precio publicado
    for (const s of lista(crudo.series)) {
      const clave = `${s.producto}|${s.ciudad}`;
      const serie = s.desde && new Serie(aMes(s.desde), lista(s.precios), { ...s, fuenteHasta: s.hasta ? aMes(s.hasta) : null });
      if (serie && serie.ultimo !== null) this.series.set(clave, serie);
      else if (s.apartados) this.apartadas.add(clave);
    }
    const conSerie = (parte, slug) => [...this.series.keys()].some((k) => k.split("|")[parte] === slug);
    this.productos = lista(crudo.productos).filter((p) => conSerie(0, p.slug));
    this.ciudades = lista(crudo.ciudades).filter((c) => conSerie(1, c.slug));
    if (!this.productos.length || !this.ciudades.length) throw new Error("la instantánea no trae precios");
    this.ultimoMes = Math.max(...[...this.series.values()].map((s) => s.ultimo));
    this.fuentes = lista(crudo.fuentes);
    this.mayorista = diarios(crudo.mayorista, crudo);
    this.diario = diarios(crudo.minorista_diario, crudo);
    this.calidad = crudo.calidad || {};
  }
  producto(slug) { return this.productos.find((p) => p.slug === slug); }
  ciudad(slug) { return this.ciudades.find((c) => c.slug === slug); }
  serie(producto, ciudad) { return this.series.get(`${producto}|${ciudad}`) || null; }
  todoApartado(producto, ciudad) { return this.apartadas.has(`${producto}|${ciudad}`); }

  /** Tiene algun precio en los ultimos seis meses. Lo que no, se ofrece aparte. */
  reciente(producto, ciudad) { return this.serie(producto, ciudad)?.ultimo > this.ultimoMes - MESES_RECIENTES; }

  get categorias() { return porCategoria(this.productos); }

  /** El indice pedido ("ipc") como Serie, o null si no vino. */
  indicador(clave) {
    const i = this.crudo.indicadores?.[clave];
    if (!i || !Array.isArray(i.valores) || !i.desde) return null;
    return Object.assign(new Serie(aMes(i.desde), i.valores), { nombre: i.nombre || clave });
  }

  /** "pollo-en-la-paz" -> {producto, ciudad}. Prueba cada corte porque un nombre puede llevar "-en-". */
  leerHash(hash) {
    const texto = hash.replace(/^#/, "").toLowerCase();
    for (const p of this.productos) {
      for (const c of this.ciudades) {
        if (texto === `${p.slug}-en-${c.slug}`) return { producto: p.slug, ciudad: c.slug };
      }
    }
    return null;
  }
}
