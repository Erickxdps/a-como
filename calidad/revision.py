"""Decide qué precios se publican, cuáles se convierten y cuáles se apartan.

Son cuatro reglas, siempre en este orden. Lo que aparta una ya no lo mira la siguiente:

1. Mes repetido: casi todos los precios del mes son idénticos a los del mes anterior.
2. Copia: dos ciudades traen el mismo número, con centavos y todo, en 20 meses o más.
3. Decisiones escritas caso por caso: unidad real o motivo para apartar (datos/reglas_unidad.json).
4. Salto suelto: el precio se dispara, vuelve a su nivel y ninguna otra ciudad se movió.
"""

import json
from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal
from itertools import combinations
from pathlib import Path
from statistics import median

from calidad.modelo import ETIQUETAS, Dato, Veredicto, a_unidad_base

ARCHIVO_REGLAS = Path(__file__).resolve().parent.parent / "datos" / "reglas_unidad.json"

SERIES_MINIMAS = 20  # con menos series no se puede decir que un mes entero se repitió
PARTE_REPETIDA = 0.9  # lo normal es menos de 0.6: el pan y la leche casi no se mueven
COINCIDENCIAS_MINIMAS = 20  # meses con el mismo número para hablar de copia
PRECIOS_DISTINTOS = 5  # el pan a 0,40 durante años en dos ciudades no es una copia
SALTO_MINIMO = Decimal("1.5")  # una vez y media, para arriba o para abajo
SALTO_EN_LA_PUNTA = Decimal("2")  # con un solo lado para comparar se exige el doble
VENTANA = 6  # meses que se miran a cada lado


def leer_reglas(archivo: Path = ARCHIVO_REGLAS) -> list[dict]:
    return json.loads(archivo.read_text(encoding="utf-8"))["reglas"]


def familia(producto: str) -> str:
    """Todos los arroces van juntos y todas las papas también; la res y el pollo no."""
    return producto if producto.startswith("Meat") else producto.split(" (")[0]


def con_coma(valor: Decimal) -> str:
    return str(valor).replace(".", ",")


def numero_de_mes(mes: str) -> int:
    """"2018-09" -> meses contados desde el año 0, para poder restar."""
    return int(mes[:4]) * 12 + int(mes[5:7]) - 1


class Revision:
    """Los datos y lo que se va decidiendo sobre cada uno. La clave es (serie, mes)."""

    def __init__(self, datos: Iterable[Dato], reglas: list[dict]):
        self.datos = {(d.serie, d.mes): d for d in sorted(datos, key=lambda d: (d.serie, d.mes))}
        self.reglas = reglas
        self.unidad = {clave: ETIQUETAS[d.unidad] for clave, d in self.datos.items()}
        self.evidencia: dict = {}  # clave -> por qué se cambió la unidad
        self.apartados: dict = {}  # clave -> (motivo, detalle, gemela)

    def apartar(self, clave, motivo, detalle, gemela=None):
        self.apartados.setdefault(clave, (motivo, detalle, gemela))

    def precio_base(self, clave) -> Decimal:
        return a_unidad_base(self.datos[clave].precio, self.unidad[clave])


def regla_mes_repetido(rev: Revision) -> None:
    por_mes = defaultdict(dict)
    for (serie, mes), dato in rev.datos.items():
        por_mes[mes][serie] = dato.precio
    meses = sorted(por_mes)
    for antes, mes in zip(meses, meses[1:], strict=False):
        comunes = por_mes[antes].keys() & por_mes[mes].keys()
        iguales = sum(por_mes[antes][s] == por_mes[mes][s] for s in comunes)
        if len(comunes) >= SERIES_MINIMAS and iguales >= PARTE_REPETIDA * len(comunes):
            for serie in por_mes[mes]:
                rev.apartar((serie, mes), "mes_repetido",
                            f"{iguales} de {len(comunes)} precios de {mes} son idénticos a los de "
                            f"{antes}: parece el mes anterior cargado dos veces.")


def regla_copia(rev: Revision) -> None:
    iguales = defaultdict(list)  # par de series -> meses con el mismo número
    por_precio = defaultdict(list)
    inicio: dict = {}  # (producto, ciudad) -> primer mes con dato, con cualquier etiqueta
    ficha = {}
    for clave, dato in rev.datos.items():
        ficha[dato.serie] = lugar = (dato.producto, dato.ciudad)
        inicio[lugar] = min(dato.mes, inicio.get(lugar, dato.mes))
        if clave not in rev.apartados:
            por_precio[dato.mes, dato.precio].append(dato.serie)
    for (mes, precio), series in por_precio.items():
        for a, b in combinations(series, 2):
            if ficha[a][1] != ficha[b][1]:
                iguales[a, b].append((mes, precio))

    # Los precios redondos (5,00 o 7,50) coinciden solos: no cuentan como prueba.
    copias = []
    for (a, b), vistos in iguales.items():
        con_centavos = [precio for _, precio in vistos if precio % Decimal("0.5") != 0]
        if (len(con_centavos) >= COINCIDENCIAS_MINIMAS
                and len(set(con_centavos)) >= PRECIOS_DISTINTOS):
            copias.append((a, b, vistos))
    # Primero el par con más coincidencias, para que la gemela sea la más clara.
    for a, b, vistos in sorted(copias, key=lambda c: (-len(c[2]), c[0], c[1])):
        # La original es la que se registra desde antes; si empatan, no se sabe y salen las dos.
        inicio_a, inicio_b = inicio[ficha[a]], inicio[ficha[b]]
        parejas = [(a, b)] if inicio_a >= inicio_b else []
        parejas += [(b, a)] if inicio_b >= inicio_a else []
        for copia, original in parejas:
            producto, ciudad = ficha[original]
            for mes, precio in vistos:
                rev.apartar((copia, mes), "copia_de_otra_serie",
                            f"Trae {con_coma(precio)}, el mismo número que «{producto}» de {ciudad}; "
                            f"las dos series coinciden en {len(vistos)} meses.", original)


def regla_decisiones(rev: Revision) -> None:
    for regla in rev.reglas:
        for clave in [c for c in rev.datos if c[0] == regla["serie"]]:
            if not any(desde <= clave[1] and (hasta is None or clave[1] <= hasta)
                       for desde, hasta in regla["tramos"]):
                continue
            if "apartar" in regla:
                rev.apartar(clave, regla["apartar"], regla["evidencia"])
            else:
                rev.unidad[clave] = regla["unidad_real"]
                rev.evidencia[clave] = regla["evidencia"]


def regla_salto(rev: Revision) -> None:
    series = defaultdict(dict)  # serie -> {número de mes: precio base}
    parientes = defaultdict(set)  # (familia, tipo) -> series que se pueden comparar
    for clave, dato in rev.datos.items():
        if clave not in rev.apartados:
            series[dato.serie][numero_de_mes(dato.mes)] = rev.precio_base(clave)
            parientes[familia(dato.producto), dato.tipo].add((dato.serie, dato.ciudad))

    def cambio(serie, n):
        """Veces que el precio se aleja de sus vecinos (2 es el doble, -2 la mitad) y su limite.

        Tiene que alejarse para el mismo lado de los meses de antes y de los de después: un
        alza que se queda no es un salto suelto. En la punta de la serie solo hay un lado.
        """
        valores = series[serie]
        lados = ([valores[i] for i in range(n - VENTANA, n) if i in valores],
                 [valores[i] for i in range(n + 1, n + VENTANA + 1) if i in valores])
        veces = [valores[n] / median(lado) for lado in lados if len(lado) >= 2]
        if not veces:
            return Decimal(1), SALTO_MINIMO
        limite = SALTO_MINIMO if len(veces) == 2 else SALTO_EN_LA_PUNTA
        if max(veces) < 1:
            return -1 / max(veces), limite
        return max(min(veces), Decimal(1)), limite

    for clave, dato in rev.datos.items():
        if clave in rev.apartados:
            continue
        n = numero_de_mes(dato.mes)
        salto, limite = cambio(dato.serie, n)
        if abs(salto) < limite:
            continue
        # Hay respaldo si otra ciudad se movió al mismo lado al menos la mitad, ese mes o en uno
        # de los dos de al lado: un bloqueo o una helada no llega a todas el mismo día.
        mitad = 1 + (abs(salto) - 1) / 2
        otras = [cambio(serie, cerca)[0] for serie, ciudad
                 in parientes[familia(dato.producto), dato.tipo]
                 for cerca in (n - 1, n, n + 1)
                 if ciudad != dato.ciudad and cerca in series[serie]]
        if not any(o * salto > 0 and abs(o) >= mitad for o in otras):
            direccion = "más alto" if salto > 0 else "más bajo"
            rev.apartar(clave, "salto_sin_explicacion",
                        f"Trae {con_coma(dato.precio)}, {con_coma(round(abs(salto), 1))} veces {direccion} que los meses "
                        "vecinos, y ninguna otra ciudad se movió así.")


REGLAS = (regla_mes_repetido, regla_copia, regla_decisiones, regla_salto)


def revisar(datos: Iterable[Dato], decisiones: list[dict] | None = None,
            reglas=REGLAS) -> list[Veredicto]:
    """Un veredicto por dato, ordenados por serie y mes."""
    rev = Revision(datos, leer_reglas() if decisiones is None else decisiones)
    for regla in reglas:
        regla(rev)

    veredictos = []
    for clave, dato in rev.datos.items():
        unidad = rev.unidad[clave]
        if clave in rev.apartados:
            motivo, detalle, gemela = rev.apartados[clave]
            estado, precio = "apartada", None
        else:
            precio, gemela = rev.precio_base(clave), None
            if unidad == ETIQUETAS[dato.unidad]:
                estado, motivo, detalle = "ok", "", ""
            else:
                estado, motivo, detalle = "convertida", "etiqueta_equivocada", rev.evidencia[clave]
        veredictos.append(Veredicto(dato.serie, dato.mes, estado, unidad, precio,
                                    motivo, detalle, gemela))
    return veredictos
