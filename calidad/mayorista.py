"""Revision de los precios mayoristas del SIIP.

Reglas, en orden:
1. Un promedio mensual se aparta si TODO con lo que se lo puede comparar dice que esta lejos: su propia
   historia cercana y las otras ciudades el mismo mes. Si subio en todas partes, el alza es real y queda.
2. Un precio diario se compara solo con la historia de su ciudad. Comparar con otras ciudades no sirve:
   del 7 al 10 de diciembre de 2026 la fuente publico varios productos corridos de fila en todas a la vez.
3. Si ese dia fallo una parte grande de los datos, se aparta el dia entero: los que parecen bien pueden
   estar corridos tambien.
"""

from collections import defaultdict
from statistics import median

LEJOS = 2  # mas del doble o menos de la mitad
MESES_CERCA = 4
MINIMO = 3  # con menos datos no hay contra que comparar
PARTE_MALA = 0.15  # desde aqui se desconfia del dia entero

LEJOS_DE_TODO = "lejos_de_todo"
LEJOS_DE_SU_HISTORIA = "lejos_de_su_historia"
SIN_COMPARACION = "sin_comparacion"
DIA_MEZCLADO = "dia_con_datos_mezclados"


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
    apartados, cuantos, malos = {}, defaultdict(int), defaultdict(int)
    for clave, precio in dias.items():
        producto, ciudad, dia = clave
        n, serie = _numero(dia), historia[(producto, ciudad)]
        antes = [serie[m] for m in range(n - MESES_CERCA, n) if m in serie]
        cuantos[dia] += 1
        if not antes:
            apartados[clave] = SIN_COMPARACION
        elif _esta_lejos(precio, median(antes)):
            apartados[clave] = LEJOS_DE_SU_HISTORIA
            malos[dia] += 1
    for clave in dias:
        dia = clave[2]
        if malos[dia] >= MINIMO and malos[dia] / cuantos[dia] >= PARTE_MALA:
            apartados[clave] = DIA_MEZCLADO
    return apartados
