"""Precios al por mayor, por dia, del SIIP (Ministerio de Producción).

Cada producto tiene una pagina con los promedios mensuales desde 2019 y los dias del ultimo mes. Los datos
vienen escritos dentro de la pagina como JSON.
"""

import json
import logging
import re
import time
from datetime import date
from decimal import Decimal

from calidad.diarios import promedios_con_dias_malos, revisar_dias, revisar_meses

from . import mercado
from .catalogo import CATALOGO, nombres_de_ciudades
from .constancia import ArchivoRaro
from .descarga import NoSePudoBajar, bajar

log = logging.getLogger("acomo")
DIRECCION = "https://siip.produccion.gob.bo/repSIIP2/resultadoSispamDiario.php"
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
    if not isinstance(tabla, dict):  # sin datos manda una lista vacia
        raise ArchivoRaro(f"{producto['titulo']}: la pagina no trae precios")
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
            filas.append((producto["slug"], nombres[ciudad], periodo, fecha, precio))
    if not filas:
        raise ArchivoRaro(f"{producto['titulo']}: la pagina no trae precios")
    if len({f[3].year for f in filas if f[2] == "dia"}) > 1:  # solo dice el mes una vez: no se sabria cual es cual
        raise ArchivoRaro(f"{producto['titulo']}: trae dias de dos anios distintos")
    return filas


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
    return mercado.escribir(filas)


def revisar(meses, dias):
    malos = revisar_meses(meses)
    apartados = revisar_dias(dias, {k: v for k, v in meses.items() if k not in malos})
    return promedios_con_dias_malos(meses, apartados) | malos, apartados


def guardar(rec, contenido, ultima):
    mercado.guardar(rec, contenido, revisar)


def copia(contenido):
    return mercado.copia("siip")
