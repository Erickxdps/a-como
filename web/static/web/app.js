// Une los datos con la pagina: guarda que se eligio y vuelve a escribir cada seccion.
import { $, abreEnlace, el, precioPintado } from "./dom.js";
import { anioDe, aMes, bs, cantidad, cargar, comparar, enFrase, enLista, nombreDia, nombreMes, numero, referencias, unidadDe } from "./datos.js";
import { barrasCiudades, dibujar, filaCambio, filaSinCambio, opcion, opcionesPorGrupo, poner } from "./piezas.js";
import * as mayorista from "./mayorista.js";
import * as canasta from "./canasta.js";

let datos;
const estado = { producto: "", ciudad: "", cantidades: new Map(), malas: new Set(), esEjemplo: true, guardada: false };

const nombreCiudad = (slug) => datos.ciudad(slug)?.nombre || slug;

/* ---------- 1. A como esta ---------- */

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
      el("dt", null, `La fuente no trae ${enFrase(p.nombre)} en ${ciudad}.`),
      el("dd", null, "Sí hay precio en:"),
      el("dd", { class: "opciones" }, otras.map((c) =>
        el("button", { type: "button", class: "boton", onclick: () => { elegir({ ciudad: c.slug }); $("ciudad").focus(); } }, c.nombre)))));
    poner("contexto", "");
    poner("nota-serie", "");
    dibujar("grafico-precio", null);
    return;
  }

  const mes = serie.ultimo, ahora = serie.en(mes), viejo = datos.ultimoMes - mes > 2;
  cartel.replaceChildren(
    el("p", { class: "cartel-nombre" }, p.nombre),
    precioPintado(bs(ahora)),
    el("p", { class: "cartel-pie" }, `${u.el} en ${ciudad}, `, el("strong", null, viejo ? `último dato: ${nombreMes(mes)}` : nombreMes(mes))),
    mayorista.lineaCartel(datos.mayorista, p, estado.ciudad) || "");

  const puntos = referencias(serie, mes);
  $("cambios").replaceChildren(...puntos.map((r) => r.mes === null
    ? filaSinCambio(r.titulo, "No hay precio para comparar")
    : filaCambio(r.titulo, r.mes, serie.en(r.mes), ahora, viejo ? `En ${nombreMes(mes)},` : undefined)));
  poner("contexto", fraseIndicadores(puntos[0].mes, mes));

  dibujar("grafico-precio", serie.hasta(datos.ultimoMes), {
    titulo: `Precio de ${enFrase(p.nombre)} en ${ciudad}, por ${u.uno}`,
    marcas: puntos.map((r) => r.mes).filter((m) => m !== null),
  });

  const notas = [];
  if (p.nota) notas.push(p.nota);
  if (mes < datos.ultimoMes) notas.push(`El último precio de esta serie es de ${nombreMes(mes)}; después la fuente no trae más.`);
  if (serie.apartados) notas.push(serie.apartados === 1 ? "Apartamos 1 precio dudoso de esta serie." : `Apartamos ${numero(serie.apartados)} precios dudosos de esta serie.`);
  if (serie.convertidos) notas.push(serie.convertidos === 1 ? "Corregimos la unidad de 1 precio." : `Corregimos la unidad de ${numero(serie.convertidos)} precios.`);
  poner("nota-serie", notas.join(" "));
}

/** Pone el cambio al lado de la inflacion y del dolar, si esos indicadores vinieron. */
function fraseIndicadores(antes, ahora) {
  if (antes === null) return "";
  const frases = [], ipc = datos.indicador("ipc"), dolar = datos.indicador("dolar");
  if (ipc?.en(antes) > 0 && ipc.en(ahora) > 0) {
    const c = comparar(ipc.en(antes), ipc.en(ahora));
    const que = { sube: `subieron ${c.porcentaje}`, baja: `bajaron ${c.porcentaje}`, igual: "casi no se movieron" }[c.sentido];
    frases.push(`En ese año, todos los precios del país en conjunto (${ipc.nombre}) ${que}.`);
  }
  if (dolar?.en(antes) > 0 && dolar.en(ahora) > 0) {
    frases.push(`El dólar (${dolar.nombre}) pasó de ${bs(dolar.en(antes))} a ${bs(dolar.en(ahora))}.`);
  }
  return frases.join(" ");
}

/* ---------- 2. Donde esta mas barato ---------- */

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
    poner("resumen-ciudades", `Para ${enFrase(p.nombre)} la fuente solo trae ${barata.ciudad.nombre}: ${bs(barata.precio)} ${u.el} en ${nombreMes(mes)}. No hay con qué comparar.`);
  } else if (barata.precio === cara.precio) {
    poner("resumen-ciudades", `${p.nombre} en el mercado, ${nombreMes(mes)}: el precio es el mismo en todas, ${bs(barata.precio)} ${u.el}.`);
  } else {
    poner("resumen-ciudades", `${p.nombre} en el mercado, ${nombreMes(mes)}: lo más barato está en ${barata.ciudad.nombre} y lo más caro en ${cara.ciudad.nombre}, ${bs(cara.precio - barata.precio)} más por ${u.uno}.`);
  }

  const sin = todas.filter((f) => f.serie.en(mes) === null).map((f) => `${f.c.nombre} (último precio: ${nombreMes(f.serie.ultimo)})`);
  const nunca = datos.ciudades.filter((c) => !datos.serie(p.slug, c.slug)).map((c) => c.nombre);
  poner("nota-ciudades", [
    filas.length > 1 && "Toca una ciudad para ver su historia.",
    sin.length && `Sin dato en ${nombreMes(mes)}: ${enLista(sin)}.`,
    nunca.length && `La fuente no trae este producto en ${enLista(nunca)}.`,
  ].filter(Boolean).join(" "));
}

/* ---------- 3. Con Bs 100 ---------- */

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

/* ---------- 4. Mi canasta ---------- */

function armarCanasta() {
  const grupos = [...datos.categorias].map(([nombre, productos]) => el("fieldset", null,
    el("legend", null, nombre),
    productos.map((p) => {
      const u = unidadDe(p), id = `cuanto-${p.slug}`, salto = p.unidad === "unidad" ? 10 : 1;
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
    })));
  $("productos-canasta").replaceChildren(...grupos);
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
  llenarCampos();
  pintarCanasta();
}

function pintarCanasta() {
  const ciudad = nombreCiudad(estado.ciudad);
  const c = canasta.cuenta(datos, estado.ciudad, estado.cantidades);
  poner("estado-canasta", estado.esEjemplo
    ? "Esta es una canasta de ejemplo. Cambia las cantidades por las tuyas."
    : `Esta es tu canasta.${estado.guardada ? " Queda guardada en este navegador." : " Este navegador no deja guardarla: se pierde al cerrar."}`);

  for (const p of datos.productos) {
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

  const faltan = c.faltan.map(({ producto, serie }) => el("li", null, `${producto.nombre}: ${serie ? `el último precio es de ${nombreMes(serie.ultimo)}` : "la fuente no lo trae en esta ciudad"}.`));
  for (const slug of estado.malas) faltan.push(el("li", null, `${datos.producto(slug).nombre}: la cantidad no es un número válido.`));
  $("faltan").hidden = !faltan.length;
  $("faltan").replaceChildren(el("p", null, "Queda fuera de la suma:"), el("ul", null, faltan));

  if (c.total === null) {
    const vacia = !c.pedidos.length;
    $("cartel-total").replaceChildren(
      el("p", { class: "cartel-nombre" }, vacia ? "Canasta vacía" : "Sin total"),
      el("p", { class: "cartel-pie" }, vacia ? "Pon alguna cantidad para ver cuánto cuesta." : `Ningún producto elegido tiene precio reciente en ${ciudad}.`));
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

/* ---------- 5. Lo que la fuente tenia mal ---------- */

function tablaCaso(e) {
  const meses = Array.isArray(e?.meses) ? e.meses : [];
  if (!meses.length) return null;
  const conOtra = Array.isArray(e.otra) && e.otra.some((v) => v !== null);
  const precio = (v) => (v === null || v === undefined ? "sin dato" : numero(v, 2));
  return el("table", { class: "tabla-caso" },
    el("caption", null, "Bolivianos, tal como venían en la fuente"),
    el("thead", null, el("tr", null, el("th", { scope: "col" }, "Mes"), el("th", { scope: "col" }, e.etiqueta_fuente || "En la fuente"),
      conOtra && el("th", { scope: "col" }, e.etiqueta_otra || "Otra serie"))),
    el("tbody", null, meses.map((m, i) => {
      const v = e.fuente?.[i], otro = conOtra ? e.otra[i] : null;
      const igual = conOtra && v !== null && v !== undefined && v === otro;
      return el("tr", { class: igual && "igual" },
        el("th", { scope: "row" }, nombreMes(aMes(m))),
        el("td", null, el("span", { class: "valor" }, precio(v))),
        conOtra && el("td", null, el("span", { class: "valor" }, precio(otro)), igual && el("span", { class: "mismo" }, "el mismo")));
    })));
}

function pintarErrores() {
  const q = datos.calidad, casos = Array.isArray(q.casos) ? q.casos : [];
  // Va primero el caso que mejor se ve: dos series con el mismo numero.
  const coincide = (c) => (c.ejemplo?.otra || []).filter((v, i) => v !== null && v === c.ejemplo.fuente?.[i]).length;
  const principal = casos.find((c) => coincide(c) > 1) || casos.find((c) => c.ejemplo) || casos[0];
  const texto = (c) => [c.detalle, c.datos && !String(c.detalle).includes(c.datos) ? `Precios afectados: ${numero(c.datos)}.` : ""].filter(Boolean).join(" ");
  const otros = casos.filter((c) => c !== principal);
  $("casos").replaceChildren(...[
    principal && el("div", { class: "caso" },
      el("div", null, el("h3", null, principal.titulo), el("p", null, texto(principal)),
        coincide(principal) > 1 && el("p", null, "Dos series distintas no repiten el mismo precio hasta el último centavo, mes tras mes. Una es copia de la otra, y la copia no se publica.")),
      tablaCaso(principal.ejemplo)),
    otros.length > 0 && el("div", { class: "otros-casos" }, el("h3", null, "Otros errores que encontramos"),
      otros.map((c) => el("details", null, el("summary", null, c.titulo),
        el("div", { class: "caso" }, el("p", null, texto(c)), tablaCaso(c.ejemplo))))),
  ].filter(Boolean));

  const cifras = [["leidos", "precios leídos de la fuente"], ["publicados", "publicados en esta página"],
    ["apartados", "apartados por dudosos"], ["sin_usar", "sin usar: son al por mayor o repiten un producto con otra etiqueta"]]
    .filter(([clave]) => Number.isFinite(q[clave]));
  $("cifras").replaceChildren(...cifras.map(([clave, que]) => el("div", null, el("dt", null, que), el("dd", null, numero(q[clave])))));
  poner("nota-cifras", [
    "Son las cuentas de la fuente de precios de mercado.",
    q.leidos === q.publicados + q.apartados + q.sin_usar && "Los leídos son la suma de los otros tres.",
    Number.isFinite(q.convertidos) && (q.convertidos
      ? `Corregidos: ${numero(q.convertidos)} de los publicados tenían la unidad mal puesta.`
      : "Corregidos: ninguno de los publicados tenía la unidad mal puesta."),
  ].filter(Boolean).join(" "));
}

/* ---------- 6. De donde salen los datos ---------- */

function pintarFuentes() {
  $("lista-fuentes").replaceChildren(...datos.fuentes.map((f) => {
    const url = abreEnlace(f.url);
    return el("li", null,
      url ? el("a", { href: url }, f.nombre) : el("strong", null, f.nombre),
      f.atribucion && el("p", null, `Atribución: ${f.atribucion}`),
      f.licencia && el("p", null, `Licencia: ${f.licencia}`));
  }));
  const g = String(datos.crudo.generado || "").split("-").map(Number);
  const m = datos.mayorista;
  $("limite-mayor").hidden = $("ir-mayor").hidden = !m;
  poner("fechas", `El último precio de mercado es de ${nombreMes(datos.ultimoMes)}${m ? ` y el último al por mayor, del ${nombreDia(m.hoy)}` : ""}.` +
    (g.length === 3 && g.every(Number.isFinite) ? ` Esta página se armó el ${g[2]} de ${nombreMes(g[0] * 12 + g[1] - 1)}.` : ""));
}

/* ---------- Estado y arranque ---------- */

function pintar() {
  const p = datos.producto(estado.producto), serie = datos.serie(estado.producto, estado.ciudad);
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

function preparar() {
  $("producto").replaceChildren(...opcionesPorGrupo(datos.categorias));
  $("ciudad").replaceChildren(...datos.ciudades.map(opcion));
  $("ciudad-canasta").replaceChildren(...datos.ciudades.map(opcion));

  const [p] = datos.productos;
  const c = datos.ciudades.find((x) => datos.serie(p.slug, x.slug));
  Object.assign(estado, { producto: p.slug, ciudad: c.slug }, datos.leerHash(location.hash));

  const guardada = canasta.recordar();
  Object.assign(estado, { cantidades: guardada || canasta.canastaEjemplo(datos), esEjemplo: !guardada, guardada: Boolean(guardada) });
  armarCanasta();
  llenarCampos();

  $("provisional").hidden = !datos.crudo.provisional;
  $("indice").hidden = false;
  $("pagina").hidden = false; // antes de dibujar: los graficos necesitan medir su ancho
  pintar();
  mayorista.preparar(datos.mayorista, estado.producto, estado.ciudad);
  pintarErrores();
  pintarFuentes();

  $("producto").addEventListener("change", (e) => elegir({ producto: e.target.value }));
  $("ciudad").addEventListener("change", (e) => elegir({ ciudad: e.target.value }));
  $("ciudad-canasta").addEventListener("change", (e) => elegir({ ciudad: e.target.value }));
  $("restablecer").addEventListener("click", () => { canasta.olvidar(); ponerCanasta(canasta.canastaEjemplo(datos), true); });
  $("vaciar").addEventListener("click", () => {
    estado.guardada = canasta.guardar(new Map());
    ponerCanasta(new Map(), false);
  });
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
    const destino = $(enlace.dataset.ir);
    destino.scrollIntoView({ block: destino.matches("select") ? "center" : "start" });
    destino.focus({ preventScroll: true });
  });
}
for (const f of ["pregunta", "form-canasta"]) $(f).addEventListener("submit", (e) => e.preventDefault());
$("reintentar").addEventListener("click", iniciar);
iniciar();
