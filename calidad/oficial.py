"""Compara la limpieza con la respuesta correcta: la unidad que declaran el INE y la FAO.

`datos/unidades_oficiales.csv` dice en que unidad publica cada precio su fuente original. Solo entran los
meses en que el numero es identico al de la base del PMA: asi se sabe que es el mismo dato.
"""

import csv
from decimal import Decimal
from pathlib import Path

from calidad.modelo import CONTENIDO, ETIQUETAS

ARCHIVO = Path(__file__).resolve().parent.parent / "datos" / "unidades_oficiales.csv"


def _siguiente(mes):
    anio, m = int(mes[:4]), int(mes[5:])
    return f"{anio + m // 12}-{m % 12 + 1:02}"


def _meses(tramos):
    """'2018-01:2018-03 2019-05' -> los cuatro meses"""
    for tramo in tramos.split():
        mes, _, hasta = tramo.partition(":")
        yield mes
        while mes < hasta:
            mes = _siguiente(mes)
            yield mes


def _contenido(cantidad, unidad):
    return Decimal(cantidad) * (Decimal("0.001") if unidad == "g" else CONTENIDO[unidad])


def unidades_oficiales():
    """{(serie, mes): cuantos kilos, litros o unidades trae de verdad}"""
    with open(ARCHIVO, encoding="utf-8") as f:
        return {
            (fila["serie"], mes): _contenido(fila["cantidad"], fila["unidad"])
            for fila in csv.DictReader(f)
            for mes in _meses(fila["meses"])
        }


def comprobar(datos, veredictos):
    oficial = unidades_oficiales()
    etiqueta = {(d.serie, d.mes): CONTENIDO[ETIQUETAS[d.unidad]] for d in datos}
    comparados = [k for k in etiqueta if k in oficial]
    publicados = [v for v in veredictos if v.estado != "apartada" and (v.serie, v.mes) in oficial]
    return {
        "comparados": len(comparados),
        "mal_en_la_fuente": sum(etiqueta[k] != oficial[k] for k in comparados),
        "publicados": len(publicados),
        "bien_publicados": sum(CONTENIDO[v.unidad_real] == oficial[(v.serie, v.mes)] for v in publicados),
    }
