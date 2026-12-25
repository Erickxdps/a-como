"""Revision de los precios por dia: los mayoristas del SIIP y los minoristas del OAP.

Reglas, en orden:
1. Un promedio mensual se aparta si TODO con lo que se lo puede comparar dice que esta lejos: su propia
   historia cercana y las otras ciudades el mismo mes. Si subio en todas partes, el alza es real y queda.
2. Un precio por dia se compara con los promedios de los meses anteriores en su ciudad. Comparar con otras
   ciudades no sirve: del 7 al 10 de diciembre de 2026 el SIIP publico varios productos corridos de fila en
   todas a la vez.
3. Si la fuente no trae promedios mensuales (el OAP), la comparacion es con los dias cercanos de todas las
   ciudades.
4. Si ese dia fallo una parte grande de los datos, se aparta el dia entero: los que parecen bien pueden
   estar corridos tambien.
5. Si un mes tiene dias apartados, tambien se aparta su promedio: el que publica la fuente ya los trae sumados.
"""

from collections import defaultdict
from datetime import timedelta
from statistics import median

LEJOS = 2  # mas del doble o menos de la mitad
MESES_CERCA = 4
DIAS_CERCA = timedelta(days=15)
MINIMO = 3  # con menos datos no hay contra que comparar
PARTE_MALA = 0.15  # desde aqui se desconfia del dia entero

LEJOS_DE_TODO = "lejos_de_todo"
LEJOS_DE_SU_HISTORIA = "lejos_de_su_historia"
LEJOS_DE_LO_CERCANO = "lejos_de_los_dias_cercanos"
SIN_COMPARACION = "sin_comparacion"
DIA_MEZCLADO = "dia_con_datos_mezclados"
PROMEDIO_CON_DIAS_MALOS = "promedio_con_dias_malos"


def _numero(mes):
    return mes.year * 12 + mes.month


def _esta_lejos(precio, referencia):
    return precio > referencia * LEJOS or precio * LEJOS < referencia


def revisar_meses(meses):
    """`meses` es {(producto, ciudad, primer dia del mes): precio}. Devuelve {clave: motivo} de los apartados."""
    por_serie, por_mes = defaultdict(dict), defaultdict(dict)
    for (producto, ciudad, mes), precio in meses.items():
        por_serie[(producto, ciudad)][_numero(mes)] = precio
        por_mes[(producto, mes)][ciudad] = precio
    apartados = {}
    for clave, precio in meses.items():
        producto, ciudad, mes = clave
        n, serie = _numero(mes), por_serie[(producto, ciudad)]
        cerca = [serie[m] for m in range(n - MESES_CERCA, n + MESES_CERCA + 1) if m != n and m in serie]
        otras = [p for c, p in por_mes[(producto, mes)].items() if c != ciudad]
        referencias = [median(r) for r in (cerca, otras) if len(r) >= MINIMO]
        if not referencias:
            apartados[clave] = SIN_COMPARACION
        elif all(_esta_lejos(precio, r) for r in referencias):
            apartados[clave] = LEJOS_DE_TODO
    return apartados


def revisar_dias(dias, meses):
    """`dias` es {(producto, ciudad, dia): precio}; `meses`, los promedios que ya pasaron su revision."""
    historia = defaultdict(dict)
    for (producto, ciudad, mes), precio in meses.items():
        historia[(producto, ciudad)][_numero(mes)] = precio
    apartados = {}
    for clave, precio in dias.items():
        producto, ciudad, dia = clave
        n, serie = _numero(dia), historia[(producto, ciudad)]
        antes = [serie[m] for m in range(n - MESES_CERCA, n) if m in serie]
        if not antes:
            apartados[clave] = SIN_COMPARACION
        elif _esta_lejos(precio, median(antes)):
            apartados[clave] = LEJOS_DE_SU_HISTORIA
    return _con_dias_enteros(dias, apartados)


def promedios_con_dias_malos(meses, dias_apartados):
    """{clave: motivo} de los promedios de `meses` que incluyen algun dia apartado."""
    tocados = {(producto, ciudad, dia.replace(day=1)) for producto, ciudad, dia in dias_apartados}
    return dict.fromkeys(tocados & meses.keys(), PROMEDIO_CON_DIAS_MALOS)


def revisar_dias_sin_meses(dias):
    """Para una fuente que solo publica dias sueltos."""
    por_producto = defaultdict(list)
    for (producto, _, dia), precio in dias.items():
        por_producto[producto].append((dia, precio))
    apartados = {}
    for clave, precio in dias.items():
        producto, _, dia = clave
        cerca = [p for d, p in por_producto[producto] if abs(d - dia) <= DIAS_CERCA]
        if len(cerca) <= MINIMO:  # el propio precio esta en la lista
            apartados[clave] = SIN_COMPARACION
        elif _esta_lejos(precio, median(cerca)):
            apartados[clave] = LEJOS_DE_LO_CERCANO
    return _con_dias_enteros(dias, apartados)


def _con_dias_enteros(dias, apartados):
    cuantos, malos = defaultdict(int), defaultdict(int)
    for clave in dias:
        cuantos[clave[2]] += 1
        malos[clave[2]] += apartados.get(clave, SIN_COMPARACION) != SIN_COMPARACION
    mezclados = {d for d, n in malos.items() if n >= MINIMO and n / cuantos[d] >= PARTE_MALA}
    return apartados | {clave: DIA_MEZCLADO for clave in dias if clave[2] in mezclados}
