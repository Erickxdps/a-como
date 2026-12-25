"""Decide qué precios se publican, cuáles se corrigen y cuáles se apartan.

Son seis reglas, siempre en este orden. Lo que aparta una ya no lo mira la siguiente:

1. Decisiones escritas caso por caso: unidad o producto real, o motivo para apartar (datos/decisiones.json).
2. Fuente original: el INE o la FAO publicaron otro número para ese mes.
3. Mes repetido: casi todos los precios de una ciudad son idénticos a los del mes anterior.
4. Copia: dos ciudades traen el mismo número, con centavos y todo, en 20 meses o más.
5. Salto suelto: el precio se dispara, vuelve a su nivel y ninguna otra ciudad se movió.
6. Otro nivel: de un mes a otro el precio casi se duplica o cae casi a la mitad, o encaja mejor sin la
   conversión que le toca. Lo más probable es que la fuente haya cambiado la unidad: queda apartado, aunque
   se mantenga y aunque pase en todas las ciudades, hasta que lo confirme la fuente original o una decisión.
"""

import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from decimal import Decimal
from itertools import combinations
from pathlib import Path
from statistics import median

from calidad.modelo import ETIQUETAS, Dato, Veredicto, a_unidad_base, familia, numero_de_mes
from calidad.oficial import contrastar

ARCHIVO_DECISIONES = Path(__file__).resolve().parent.parent / "datos" / "decisiones.json"

DIFERENCIA_MAXIMA = Decimal("0.05")  # con la fuente original; hasta ahí puede ser un redondeo o una corrección
DATOS_AJENOS = 3  # precios que no son de ese mes para desconfiar de la ciudad entera
SERIES_MINIMAS = 7  # con seis ya pasó que se repitieran todos de verdad (Cobija, septiembre de 2023)
PARTE_REPETIDA = 0.9  # lo normal es un tercio: el pan y la leche casi no se mueven
COINCIDENCIAS_MINIMAS = 20  # meses con el mismo número para hablar de copia
PRECIOS_DISTINTOS = 5  # el pan a 0,40 durante años en dos ciudades no es una copia
SALTO_MINIMO = Decimal("1.5")  # una vez y media, para arriba o para abajo
SALTO_AL_COMIENZO = Decimal("2")  # los primeros meses se comparan solo con los de después: se exige el doble
VENTANA = 6  # meses que se miran a cada lado
CAMBIO_DE_NIVEL = Decimal("1.8")  # veces; en 17.965 precios buenos lo pasaron dos, y los confirma la fuente original
LEJOS_DE_OTRAS = Decimal("2.2")  # veces; ninguna serie buena empezó tan lejos de las otras ciudades

POR_REVISAR = ("decision_por_revisar", "cambio_de_nivel")  # motivos que piden que una persona escriba la decisión


def leer_decisiones(archivo: Path = ARCHIVO_DECISIONES) -> list[dict]:
    return json.loads(archivo.read_text(encoding="utf-8"))["decisiones"]


def con_coma(valor: Decimal) -> str:
    return str(valor).replace(".", ",")


def veces(a: Decimal, b: Decimal) -> Decimal:
    """Cuántas veces es uno del otro: 1 si son iguales, 2 si es el doble o la mitad."""
    return max(a / b, b / a)


class Revision:
    """Los datos y lo que se va decidiendo sobre cada uno. La clave es (serie, mes)."""

    def __init__(self, datos: Iterable[Dato], decisiones: list[dict], original_antes_de: str):
        self.datos = {(d.serie, d.mes): d for d in sorted(datos, key=lambda d: (d.serie, d.mes))}
        self.decisiones = decisiones
        self.original_antes_de = original_antes_de
        self.unidad = {clave: ETIQUETAS[d.unidad] for clave, d in self.datos.items()}
        self.producto_real: dict = {}  # clave -> nombre corto, si no es el producto que dice la fuente
        self.evidencia: dict = {}  # clave -> por qué se cambió la unidad o el producto
        self.apartados: dict = {}  # clave -> (motivo, detalle, gemela)
        self.iguales_al_original: set = set()

    def apartar(self, clave, motivo, detalle, gemela=None):
        self.apartados.setdefault(clave, (motivo, detalle, gemela))

    def precio_base(self, clave) -> Decimal:
        return a_unidad_base(self.datos[clave].precio, self.unidad[clave])

    def producto(self, clave) -> str:
        return self.producto_real.get(clave, self.datos[clave].producto)


def regla_decisiones(rev: Revision) -> None:
    for decision in rev.decisiones:
        # Vale mientras la fuente traiga los precios con los que se tomó.
        visto = [(rev.datos.get((decision["serie"], mes)), Decimal(p)) for mes, p in decision.get("visto", {}).items()]
        vencida = any(dato and veces(dato.precio, precio) > 1 + DIFERENCIA_MAXIMA for dato, precio in visto)
        for clave in [c for c in rev.datos if c[0] == decision["serie"]]:
            if not any(desde <= clave[1] and (hasta is None or clave[1] <= hasta)
                       for desde, hasta in decision["tramos"]):
                continue
            if vencida:
                rev.apartar(clave, "decision_por_revisar",
                            "La fuente cambió los precios con los que se decidió qué unidad o qué producto es.")
                continue
            if "apartar" in decision:
                rev.apartar(clave, decision["apartar"], decision["evidencia"])
                continue
            if "unidad_real" in decision:
                rev.unidad[clave] = decision["unidad_real"]
            if "producto_real" in decision:
                rev.producto_real[clave] = decision["producto_real"]
            rev.evidencia[clave] = " ".join(filter(None, [rev.evidencia.get(clave), decision["evidencia"]]))


def regla_fuente_original(rev: Revision) -> None:
    rev.iguales_al_original, ajenos = contrastar(
        rev.datos.values(), rev.producto_real, rev.unidad, numero_de_mes(rev.original_antes_de))
    ajenos = {clave: original for clave, original in ajenos.items() if clave not in rev.apartados}

    cuenta = defaultdict(lambda: [0, 0])  # (ciudad, mes) -> [iguales, ajenos]
    for columna, claves in enumerate((rev.iguales_al_original, ajenos)):
        for clave in claves:
            cuenta[rev.datos[clave].ciudad, clave[1]][columna] += 1
    for clave, dato in rev.datos.items():
        iguales, otros = cuenta.get((dato.ciudad, dato.mes), (0, 0))
        if dato.tipo == "Retail" and otros >= DATOS_AJENOS and otros > iguales:
            rev.apartar(clave, "precios_de_otro_mes",
                        f"En {dato.mes}, {otros} de los {otros + iguales} precios de esta ciudad que se pueden "
                        "comparar no son los que publicaron el INE o la FAO para ese mes.")
    for clave, original in sorted(ajenos.items(), key=lambda par: par[0]):
        nuestro, oficial = rev.precio_base(clave), original.por_unidad(numero_de_mes(clave[1]))
        if abs(nuestro / oficial - 1) > DIFERENCIA_MAXIMA:
            quien = "la FAO" if original.origen == "FAO" else "el INE"
            rev.apartar(clave, "distinto_del_original",
                        f"Da {con_coma(nuestro)} y {quien} publicó {con_coma(round(oficial, 2))} para ese mes.")


def regla_mes_repetido(rev: Revision) -> None:
    por_mes = defaultdict(dict)  # (ciudad, número de mes) -> {serie: dato}
    for clave, dato in rev.datos.items():
        if clave not in rev.apartados:
            por_mes[dato.ciudad, numero_de_mes(dato.mes)][dato.serie] = dato
    comprobados = Counter((rev.datos[c].ciudad, numero_de_mes(c[1])) for c in rev.iguales_al_original)
    for (ciudad, n), este in list(por_mes.items()):
        anterior = por_mes.get((ciudad, n - 1), {})
        comunes = este.keys() & anterior.keys()
        iguales = sum(este[s].precio == anterior[s].precio for s in comunes)
        if len(comunes) < SERIES_MINIMAS or iguales < PARTE_REPETIDA * len(comunes):
            continue
        # Uno de los dos está mal. Se queda el que coincide con la fuente original; si no se sabe, salen los dos.
        for m, precios in ((n - 1, anterior), (n, este)):
            if comprobados[ciudad, m] < len(comunes) / 2:
                for dato in precios.values():
                    rev.apartar((dato.serie, dato.mes), "mes_repetido",
                                f"{iguales} de los {len(comunes)} precios de esta ciudad son idénticos en dos meses "
                                "seguidos: parece un mes cargado dos veces.")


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


def regla_salto(rev: Revision) -> None:
    series = defaultdict(dict)  # (serie, producto) -> {número de mes: precio base}
    parientes = defaultdict(set)  # (familia, tipo) -> series que se pueden comparar
    for clave, dato in rev.datos.items():
        if clave not in rev.apartados:
            serie = (dato.serie, rev.producto(clave))
            series[serie][numero_de_mes(dato.mes)] = rev.precio_base(clave)
            parientes[familia(dato.producto), dato.tipo].add((serie, dato.ciudad))

    def cambio(serie, n):
        """Veces que el precio se aleja de sus vecinos (2 es el doble, -2 la mitad) y su limite.

        Tiene que alejarse para el mismo lado de los meses de antes y de los de después: un
        alza que se queda no es un salto suelto. Los últimos meses los mira la regla del nivel.
        """
        valores = series[serie]
        antes = [valores[i] for i in range(n - VENTANA, n) if i in valores]
        despues = [valores[i] for i in range(n + 1, n + VENTANA + 1) if i in valores]
        if len(despues) < 2:
            return Decimal(1), SALTO_MINIMO
        cambios = [valores[n] / median(lado) for lado in (antes, despues) if len(lado) >= 2]
        limite = SALTO_MINIMO if len(cambios) == 2 else SALTO_AL_COMIENZO
        if max(cambios) < 1:
            return -1 / max(cambios), limite
        return max(min(cambios), Decimal(1)), limite

    for clave, dato in rev.datos.items():
        if clave in rev.apartados or clave in rev.iguales_al_original:
            continue
        n = numero_de_mes(dato.mes)
        salto, limite = cambio((dato.serie, rev.producto(clave)), n)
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


def regla_nivel(rev: Revision) -> None:
    series = defaultdict(dict)  # (serie, producto) -> {número de mes: clave}, solo al por menor
    parientes = defaultdict(list)  # (familia, mes) -> [(ciudad, precio)]
    for clave, dato in rev.datos.items():
        if clave not in rev.apartados and dato.tipo == "Retail":
            series[dato.serie, rev.producto(clave)][numero_de_mes(dato.mes)] = clave
            parientes[familia(dato.producto), dato.mes].append((dato.ciudad, rev.precio_base(clave)))

    corregidos, no_se_nota = set(), []  # meses en que la fuente arregló etiquetas; conversiones chicas
    for una in series.values():
        cuando, nivel = None, None  # el último precio bueno
        motivo, esperado = "", None  # la duda que haya desde entonces
        for n, clave in una.items():
            dato, precio = rev.datos[clave], rev.precio_base(clave)
            sin_convertir = a_unidad_base(dato.precio, ETIQUETAS[dato.unidad])
            conversion = veces(precio, sin_convertir)
            if 1 < conversion < SALTO_MINIMO:
                no_se_nota.append(clave)
            otras = [p for ciudad, p in parientes[familia(dato.producto), dato.mes] if ciudad != dato.ciudad]
            if clave in rev.iguales_al_original:
                motivo = ""
            elif nivel and (motivo or n - cuando <= VENTANA):
                esperado = nivel
                if conversion >= SALTO_MINIMO and veces(sin_convertir, nivel) < veces(precio, nivel):
                    motivo = "decision_por_revisar"
                    corregidos.add(dato.mes)
                else:
                    motivo = "cambio_de_nivel" if veces(precio, nivel) > CAMBIO_DE_NIVEL else ""
            elif len(otras) > 2:  # recién empieza, o vuelve después de medio año
                esperado = median(otras)
                motivo = "cambio_de_nivel" if veces(precio, esperado) > LEJOS_DE_OTRAS else ""
            if motivo:
                rev.apartar(clave, motivo, f"Da {con_coma(round(precio, 2))} y se esperaba algo cercano a "
                                           f"{con_coma(round(esperado, 2))}: puede que la fuente haya cambiado la unidad.")
            else:
                cuando, nivel = n, precio
    for clave in no_se_nota:
        if clave[1] in corregidos and clave not in rev.iguales_al_original:
            rev.apartar(clave, "decision_por_revisar",
                        "Ese mes la fuente corrigió la unidad de otras series: no se sabe si también la de esta.")


REGLAS = (regla_decisiones, regla_fuente_original, regla_mes_repetido, regla_copia, regla_salto, regla_nivel)


def revisar(datos: Iterable[Dato], decisiones: list[dict] | None = None, reglas=REGLAS,
            original_antes_de: str = "9999-12") -> list[Veredicto]:
    """Un veredicto por dato, ordenados por serie y mes.

    `original_antes_de` sirve para simular: de la fuente original solo se miran los meses anteriores a ese.
    """
    rev = Revision(datos, leer_decisiones() if decisiones is None else decisiones, original_antes_de)
    for regla in reglas:
        regla(rev)

    veredictos = []
    for clave, dato in rev.datos.items():
        unidad, producto_real = rev.unidad[clave], rev.producto_real.get(clave, "")
        gemela, detalle = None, rev.evidencia.get(clave, "")
        if clave in rev.apartados:
            motivo, detalle, gemela = rev.apartados[clave]
            estado, precio = "apartada", None
        else:
            precio = rev.precio_base(clave)
            cambio_la_unidad = unidad != ETIQUETAS[dato.unidad]
            estado = "convertida" if cambio_la_unidad else "ok"
            motivo = "etiqueta_equivocada" if cambio_la_unidad else "otro_producto" if producto_real else ""
        veredictos.append(Veredicto(dato.serie, dato.mes, estado, unidad, precio,
                                    motivo, detalle, gemela, producto_real))
    return veredictos
