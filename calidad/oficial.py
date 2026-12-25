"""La fuente original de los precios mensuales.

El INE levanta casi todos los precios que trae la base del PMA, y la FAO los publica con la unidad en que se
venden. `datos/fuente_original.csv` guarda las series de las dos. Sirven para apartar los precios que no son
los de ese mes (calidad/revision.py) y para medir si las correcciones de unidad aciertan (`comprobar`).
"""

import csv
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from pathlib import Path

from calidad.modelo import CONTENIDO, ETIQUETAS, familia, numero_de_mes

ARCHIVO = Path(__file__).resolve().parent.parent / "datos" / "fuente_original.csv"

# Con qué nombre publica la fuente original lo que la base del PMA llama de otra forma. Los nombres cortos
# son productos del catálogo que la base confunde con otro.
NOMBRES = {
    "Bread (wheat)": {"Bread"},
    "Eggs": {"Eggs"},
    "Milk (non-pasteurized)": {"Milk (raw)"},
    "Meat (chicken, whole)": {"Chicken meat", "Carne de pollo entero"},
    "Meat (beef, chops with bones)": {"Carne blanda de res con hueso"},
    "carne-de-res-pulpa": {"Carne de res pulpa corriente"},
    "Noodles (short)": {"Fideo corto"},
    "Potatoes (Irish, imilla)": {"Potatoes", "Papa imilla"},
    "papa-holandesa": {"Potatoes"},
    "Sugar": {"Sugar", "Azucar granulada blanca"},
    "Wheat flour": {"Wheat (flour)", "Harina de trigo (blanca/integral)"},
    "Rice (carolina, 1st)": {"Rice (first quality)", "Arroz de primera"},
    "arroz-de-primera": {"Rice (first quality)", "Arroz de primera"},
    "Rice (carolina 2da)": {"Rice (second quality)"},
    "Rice (estaquilla)": {"Rice (estaquilla)"},
    "Rice (long grain)": {"Rice (long grain)"},
    "Rice (Grano de Oro)": {"Rice (grano de oro)"},
}
MEDIO_CENTAVO = Decimal("0.005")
PARECIDO = Decimal("0.01")  # con menos de 1% de diferencia no se puede decir que sea otro precio
CERCA = 6  # meses a cada lado
MINIMO = 4  # meses iguales alrededor para decir que una serie sigue a otra


@dataclass(frozen=True)
class Original:
    origen: str
    producto: str
    contenido: Decimal  # kilos, litros o unidades que trae ese precio
    precios: dict  # número de mes -> precio

    def por_unidad(self, n: int) -> Decimal:
        return self.precios[n] / self.contenido


@cache
def originales() -> dict[str, list[Original]]:
    """{ciudad: sus series}"""
    por_ciudad = defaultdict(list)
    with open(ARCHIVO, encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            desde = numero_de_mes(fila["desde"])
            precios = {desde + i: Decimal(p) for i, p in enumerate(fila["precios"].split()) if p != "-"}
            por_ciudad[fila["ciudad"]].append(
                Original(fila["origen"], fila["producto"], Decimal(fila["contenido"]), precios)
            )
    return por_ciudad


@cache
def _nombres_de_la_familia(cual):
    return set().union(*(nombres for producto, nombres in NOMBRES.items() if familia(producto) == cual))


def contrastar(datos, productos, unidades, antes_de):
    """Compara cada precio al por menor con el que publicó la fuente original ese mes, los dos por kilo.

    `productos` y `unidades` son lo que decidió la revisión: {(serie, mes): ...}. De la fuente original se miran los
    meses anteriores a `antes_de`. Devuelve las claves que coinciden, salvo el redondeo, y {clave: Original} de las
    que no son ese precio aunque la serie sí coincide en los meses de alrededor. Lo que no se parece a ninguna serie
    original no aparece en ninguna de las dos.
    """
    series = defaultdict(dict)
    for d in datos:
        if d.tipo == "Retail":
            producto = productos.get((d.serie, d.mes), d.producto)
            series[d.serie, producto, d.ciudad][numero_de_mes(d.mes)] = d

    iguales, distintos = set(), {}
    for (_, producto, ciudad), meses in series.items():
        for original in originales()[ciudad]:
            if original.producto not in NOMBRES.get(producto, ()):
                continue
            igual, lejos = {}, set()
            for n in meses.keys() & original.precios.keys():
                if n >= antes_de:
                    continue
                d, oficial = meses[n], original.por_unidad(n)
                contenido = CONTENIDO[unidades[d.serie, d.mes]]
                nuestro = d.precio / contenido
                # A veces la base ya lo pasó a kilos y redondeó: 17,66 la cuartilla son 6,14 el kilo.
                redondeo = MEDIO_CENTAVO / contenido + MEDIO_CENTAVO / original.contenido
                igual[n] = abs(nuestro - oficial) < redondeo
                if abs(nuestro / oficial - 1) > PARECIDO:
                    lejos.add(n)
            for n, si in igual.items():
                clave = (meses[n].serie, meses[n].mes)
                cerca = [igual[i] for i in range(n - CERCA, n + CERCA + 1) if i != n and i in igual]
                if si:
                    iguales.add(clave)
                elif n in lejos and sum(cerca) >= max(MINIMO, len(cerca) / 2):
                    distintos.setdefault(clave, original)
    return iguales, {clave: original for clave, original in distintos.items() if clave not in iguales}


def comprobar(datos, veredictos):
    """Cuántos precios tenían mal la unidad y cuántos de los publicados la tienen bien.

    Solo entran los que traen el mismo número que algún producto parecido de la fuente original en esa ciudad
    y ese mes: así se sabe que son el mismo dato. No depende de lo que decidió la revisión.
    """
    oficial = {}
    for d in datos:
        if d.tipo == "Retail":
            for original in originales()[d.ciudad]:
                if (original.producto in _nombres_de_la_familia(familia(d.producto))
                        and original.precios.get(numero_de_mes(d.mes)) == d.precio):
                    oficial[d.serie, d.mes] = original.contenido
                    break
    etiqueta = {(d.serie, d.mes): CONTENIDO[ETIQUETAS[d.unidad]] for d in datos}
    publicados = [v for v in veredictos if v.estado != "apartada" and (v.serie, v.mes) in oficial]
    return {
        "comparados": len(oficial),
        "mal_en_la_fuente": sum(etiqueta[k] != contenido for k, contenido in oficial.items()),
        "publicados": len(publicados),
        "bien_publicados": sum(CONTENIDO[v.unidad_real] == oficial[v.serie, v.mes] for v in publicados),
    }
