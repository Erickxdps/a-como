"""Precios mayoristas diarios del SIIP (Ministerio de Producción).

Cada producto tiene una pagina con los promedios mensuales desde 2019 y los dias del ultimo mes. Los datos
vienen escritos dentro de la pagina como JSON. Se pasan a un CSV simple, que es lo que se guarda y se
versiona: asi el historial diario sobrevive aunque la fuente solo muestre el ultimo mes.
"""

import csv
import io
import json
import logging
import re
import time
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db.models import Max

from calidad.mayorista import revisar_dias, revisar_meses
from precios.models import PrecioMayorista, Producto, ProductoMayorista

from .catalogo import CATALOGO, ciudades, nombres_de_ciudades
from .constancia import ArchivoRaro
from .descarga import NoSePudoBajar, bajar

log = logging.getLogger("acomo")
DIRECCION = "https://siip.produccion.gob.bo/repSIIP2/resultadoSispamDiario.php"
COLUMNAS = ["producto", "ciudad", "periodo", "fecha", "precio"]
PAUSA = 3  # segundos entre paginas
FALLAS_QUE_SE_AGUANTAN = 2


def direccion(p):
    ciudades_todas = "".join(f"&d{i}={i}" for i in range(1, 11))
    return f"{DIRECCION}?DatosGen={p['grupo']}&producto={p['codigo']}{ciudades_todas}&d100=0&d101=0"


def _variable(html, nombre):
    m = re.search(rf"var {nombre} = (.*?);[ \t\r]*\n", html)
    if not m:
        raise ArchivoRaro(f"La pagina ya no trae {nombre}")
    return json.loads(m.group(1), parse_float=Decimal, parse_int=Decimal)


def leer_pagina(html, producto):
    """Devuelve las filas (producto, ciudad, periodo, fecha, precio) de una pagina."""
    titulo = re.search(r"var titulo = '(.*?)';", html)
    if not titulo or " ".join(titulo.group(1).split()) != producto["titulo"]:
        raise ArchivoRaro(f"Se esperaba {producto['titulo']!r} y llego {titulo and titulo.group(1)!r}")
    tabla, mes_actual = _variable(html, "pivotData"), int(_variable(html, "maxMes"))
    nombres, filas = nombres_de_ciudades("siip"), []
    for ciudad, unidades in tabla.items():
        if ciudad not in nombres:
            raise ArchivoRaro(f"Ciudad que no esta en el catalogo: {ciudad!r}")
        if set(unidades) != {producto["unidad_fuente"]}:
            raise ArchivoRaro(f"{producto['titulo']}: la unidad ahora es {sorted(unidades)}")
        for columna, precio in unidades[producto["unidad_fuente"]].items():
            if not precio or not (m := re.fullmatch(r"(mes|dia)-(\d{4})-(\d{1,2})", columna)):
                continue
            periodo, anio, n = m[1], int(m[2]), int(m[3])
            fecha = date(anio, n, 1) if periodo == "mes" else date(anio, mes_actual, n)
            filas.append((producto["slug"], nombres[ciudad], periodo, fecha.isoformat(), f"{Decimal(precio):.4f}"))
    if not filas:
        raise ArchivoRaro(f"{producto['titulo']}: la pagina no trae precios")
    return filas


def escribir(filas):
    salida = io.StringIO()
    hoja = csv.writer(salida, lineterminator="\n")
    hoja.writerow(COLUMNAS)
    hoja.writerows(sorted(filas))
    return salida.getvalue().encode()


def traer(bajar=bajar, dormir=time.sleep):
    filas, fallas = [], []
    for i, p in enumerate(CATALOGO["siip"]["productos"]):
        if i:
            dormir(PAUSA)
        try:
            filas += leer_pagina(bajar(direccion(p)).decode("utf-8", "replace"), p)
        except (NoSePudoBajar, ArchivoRaro, ValueError) as e:
            log.warning("SIIP, %s: %s", p["slug"], e)
            fallas.append(f"{p['slug']} ({e})")
            if len(fallas) > FALLAS_QUE_SE_AGUANTAN:
                raise NoSePudoBajar(f"Fallaron varias paginas: {'; '.join(fallas)}") from e
    return escribir(filas)


def leer(contenido):
    """Pasa el CSV a {(producto, ciudad, periodo, fecha): precio}."""
    hoja = csv.DictReader(io.StringIO(contenido.decode("utf-8")))
    if hoja.fieldnames != COLUMNAS:
        raise ArchivoRaro(f"Las columnas deben ser {', '.join(COLUMNAS)}")
    datos = {}
    for n, f in enumerate(hoja, start=2):
        try:
            clave = (f["producto"], f["ciudad"], f["periodo"], date.fromisoformat(f["fecha"]))
            precio = Decimal(f["precio"])
        except (InvalidOperation, TypeError, ValueError):
            raise ArchivoRaro(f"Fila {n}: {f}") from None
        if clave in datos or f["periodo"] not in ("mes", "dia") or not precio.is_finite() or precio <= 0:
            raise ArchivoRaro(f"Fila {n}: {f}")
        datos[clave] = precio
    if not datos:
        raise ArchivoRaro("El archivo no trae precios")
    return datos


def _productos():
    lista = CATALOGO["siip"]["productos"]
    minoristas = {p.slug: p for p in Producto.objects.all()}
    guardados = ProductoMayorista.objects.bulk_create(
        [
            ProductoMayorista(slug=p["slug"], nombre=p["nombre"], categoria=p["categoria"], unidad=p["unidad"],
                              venta=p["venta"], contenido=Decimal(p["contenido"]),
                              minorista=minoristas.get(p["minorista"]), orden=i)
            for i, p in enumerate(lista)
        ],
        update_conflicts=True, unique_fields=["slug"],
        update_fields=["nombre", "categoria", "unidad", "venta", "contenido", "minorista", "orden"],
    )
    return {p.slug: p for p in guardados}


def guardado():
    """Todo lo que ya hay en la base, tal como lo publico la fuente."""
    filas = PrecioMayorista.objects.values_list("producto__slug", "ciudad__slug", "periodo", "fecha", "precio_venta")
    return {(p, c, periodo, fecha): precio for p, c, periodo, fecha, precio in filas.iterator()}


def guardar(rec, contenido, ultima):
    """Suma lo nuevo a lo que ya habia y revisa todo junto: un dato nuevo puede cambiar el veredicto de otro."""
    llegaron, productos, lugares = leer(contenido), _productos(), ciudades()
    if raros := {c for c in llegaron if c[0] not in productos or c[1] not in lugares}:
        raise ArchivoRaro(f"Producto o ciudad que no esta en el catalogo: {sorted(raros)[0][:2]}")
    antes = guardado()
    rec.leidos = len(llegaron)
    rec.nuevos = len(llegaron.keys() - antes.keys())
    rec.cambiados = sum(1 for k, v in llegaron.items() if k in antes and antes[k] != v)

    todo = antes | llegaron
    partes = defaultdict(dict)
    for (p, c, periodo, fecha), precio in todo.items():
        partes[periodo][(p, c, fecha)] = precio
    malos_mes = revisar_meses(partes["mes"])
    malos_dia = revisar_dias(partes["dia"], {k: v for k, v in partes["mes"].items() if k not in malos_mes})
    motivos = {(p, c, "mes", f): m for (p, c, f), m in malos_mes.items()}
    motivos |= {(p, c, "dia", f): m for (p, c, f), m in malos_dia.items()}

    PrecioMayorista.objects.bulk_create(
        [
            PrecioMayorista(
                producto=productos[p], ciudad=lugares[c], periodo=periodo, fecha=fecha, precio_venta=precio,
                precio_base=None if (p, c, periodo, fecha) in motivos else precio / productos[p].contenido,
                motivo=motivos.get((p, c, periodo, fecha), ""), recoleccion=rec,
            )
            for (p, c, periodo, fecha), precio in todo.items()
        ],
        batch_size=2000, update_conflicts=True, unique_fields=["producto", "ciudad", "periodo", "fecha"],
        update_fields=["precio_venta", "precio_base", "motivo"],
    )


def ultimo_dia():
    return PrecioMayorista.objects.filter(periodo="dia", motivo="").aggregate(f=Max("fecha"))["f"]
