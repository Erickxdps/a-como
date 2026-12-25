"""Pruebas de la revisión de datos: casos hechos a mano, casos reales y control de todo el archivo."""

from collections import Counter, defaultdict
from decimal import Decimal
from itertools import combinations
from pathlib import Path
from statistics import median

import pytest

from calidad import Dato, casos_para_la_pagina, revisar
from calidad.informe import leer_csv, tabla_por_serie
from calidad.modelo import CONTENIDO, ETIQUETAS, a_unidad_base
from calidad.revision import (
    REGLAS,
    leer_reglas,
    regla_copia,
    regla_decisiones,
    regla_mes_repetido,
    regla_salto,
)

FIDEO_LA_PAZ = "Noodles (short)|Pound|Retail|La Paz City"
POLLO_LA_PAZ = "Meat (chicken, whole)|KG|Retail|La Paz City"
RES = "Meat (beef, chops with bones)|KG|Retail|"
PAPA = "Potatoes (Irish, imilla)|{}|Retail|{}"
FIDEO = "Noodles (short)|{}|Retail|{}"
CIUDADES = ("Cobija", "Cochabamba City", "La Paz City", "Oruro City", "Potosi",
            "Santa Cruz City", "Sucre", "Tarija City", "Trinidad")


def meses(desde: str, cuantos: int) -> list[str]:
    n = int(desde[:4]) * 12 + int(desde[5:]) - 1
    return [f"{i // 12}-{i % 12 + 1:02d}" for i in range(n, n + cuantos)]


def serie(producto, ciudad, precios, desde="2020-01", unidad="KG", tipo="Retail"):
    """Una serie de mentira, un precio por mes."""
    return [Dato(f"{producto}|{unidad}|{tipo}|{ciudad}", producto, ciudad, unidad, tipo, mes,
                 Decimal(str(precio)))
            for mes, precio in zip(meses(desde, len(precios)), precios, strict=True)]


def motivos(veredictos):
    return {(v.serie, v.mes): v.motivo for v in veredictos if v.estado == "apartada"}


# --- Unidades -------------------------------------------------------------------------------------

@pytest.mark.parametrize(("unidad", "precio", "por_kilo"), [
    ("KG", "7.50", "7.50"), ("Pound", "4.60", "10.00"), ("Libra", "4.60", "10.00"),
    ("Cuartilla", "28.75", "10.00"), ("11.5 KG", "115", "10.00"), ("46 KG", "460", "10.00"),
])
def test_pasa_cada_unidad_a_kilo(unidad, precio, por_kilo):
    veredicto, = revisar(serie("Sugar", "Sucre", [precio], unidad=unidad), decisiones=[])
    assert (veredicto.estado, veredicto.precio_base) == ("ok", Decimal(por_kilo))


# --- Regla 1: mes repetido ------------------------------------------------------------------------

def veinte_series(mes_1, mes_2):
    return [d for i in range(20) for d in serie(f"P{i}", "Sucre", [mes_1(i), mes_2(i)])]


def test_un_mes_igual_al_anterior_se_aparta_entero():
    veredictos = revisar(veinte_series(lambda i: 10 + i, lambda i: 10 + i), decisiones=[])
    assert set(motivos(veredictos).values()) == {"mes_repetido"}
    assert {v.mes for v in veredictos if v.estado == "apartada"} == {"2020-02"}


def test_que_algunos_precios_no_se_muevan_es_normal():
    datos = veinte_series(lambda i: 10 + i, lambda i: 10 + i + (i % 3 == 0))
    assert not motivos(revisar(datos, decisiones=[]))


# --- Regla 2: copia -------------------------------------------------------------------------------

CON_CENTAVOS = [round(6 + (i * 7 % 13) / 100, 2) for i in range(24)]


def test_la_copia_es_la_serie_mas_nueva():
    vieja = serie("Sugar", "Sucre", [6.01, *CON_CENTAVOS], desde="2019-12")
    nueva = serie("Sugar", "Cobija", CON_CENTAVOS)
    apartadas = [v for v in revisar(vieja + nueva, decisiones=[]) if v.estado == "apartada"]
    assert {v.serie for v in apartadas} == {"Sugar|KG|Retail|Cobija"}
    assert {v.gemela for v in apartadas} == {"Sugar|KG|Retail|Sucre"}
    assert len(apartadas) == 24


def test_si_no_se_sabe_cual_es_la_original_salen_las_dos():
    datos = serie("Sugar", "Sucre", CON_CENTAVOS) + serie("Sugar", "Cobija", CON_CENTAVOS)
    assert len(motivos(revisar(datos, decisiones=[]))) == 48


@pytest.mark.parametrize("precios", [
    [5.0, 5.5] * 12,  # redondos
    [0.4] * 24,  # un solo precio fijo, como el pan
    CON_CENTAVOS[:19],  # pocos meses
])
def test_coincidencias_que_no_son_copia(precios):
    datos = serie("Sugar", "Sucre", [precios[0], *precios], desde="2019-12")
    datos += serie("Sugar", "Cobija", precios)
    assert not motivos(revisar(datos, decisiones=[]))


def test_dos_nombres_en_la_misma_ciudad_no_son_copia():
    datos = serie("Rice (a)", "Oruro City", CON_CENTAVOS)
    datos += serie("Rice (b)", "Oruro City", CON_CENTAVOS)
    assert not motivos(revisar(datos, decisiones=[]))


# --- Regla 3: decisiones de una persona -----------------------------------------------------------

def test_una_decision_vale_solo_en_su_tramo():
    datos = serie("Papa", "Sucre", [4, 46, 46, 4])
    decision = {"serie": datos[0].serie, "tramos": [["2020-02", "2020-03"]],
                "unidad_real": "arroba", "evidencia": "porque sí"}
    veredictos = revisar(datos, decisiones=[decision])
    assert [v.estado for v in veredictos] == ["ok", "convertida", "convertida", "ok"]
    assert [v.precio_base for v in veredictos] == [4, 4, 4, 4]
    assert veredictos[1].detalle == "porque sí"


def test_una_decision_puede_apartar_y_no_tener_final():
    datos = serie("Pan", "Tarija City", [1, 5, 5])
    decision = {"serie": datos[0].serie, "tramos": [["2020-02", None]],
                "apartar": "unidad_no_comprobada", "evidencia": "no se sabe"}
    veredictos = revisar(datos, decisiones=[decision])
    assert [v.motivo for v in veredictos] == ["", "unidad_no_comprobada", "unidad_no_comprobada"]
    assert veredictos[1].precio_base is None


# --- Regla 4: salto suelto ------------------------------------------------------------------------

LLANO = [10] * 6


def test_un_salto_que_vuelve_se_aparta():
    veredictos = revisar(serie("Sugar", "Sucre", [*LLANO, 30, *LLANO]), decisiones=[])
    assert motivos(veredictos) == {("Sugar|KG|Retail|Sucre", "2020-07"): "salto_sin_explicacion"}


def test_un_alza_que_se_queda_no_se_toca():
    assert not motivos(revisar(serie("Sugar", "Sucre", [*LLANO, *[30] * 6]), decisiones=[]))


@pytest.mark.parametrize("corrido", [0, 1])
def test_un_pico_con_respaldo_de_otra_ciudad_se_queda(corrido):
    datos = serie("Sugar", "Sucre", [*LLANO, 30, *LLANO])
    datos += serie("Sugar", "Potosi", [*LLANO, *[10] * corrido, 22, *LLANO])
    assert not motivos(revisar(datos, decisiones=[]))


def test_el_respaldo_tiene_que_ser_para_el_mismo_lado():
    datos = serie("Sugar", "Sucre", [*LLANO, 30, *LLANO])
    datos += serie("Sugar", "Potosi", [*LLANO, 3, *LLANO])
    assert len(motivos(revisar(datos, decisiones=[]))) == 2


def test_en_el_ultimo_mes_se_exige_un_salto_mayor():
    assert not motivos(revisar(serie("Sugar", "Sucre", [*LLANO, 18]), decisiones=[]))
    assert motivos(revisar(serie("Sugar", "Sucre", [*LLANO, 21]), decisiones=[]))


# --- El archivo real ------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def datos():
    return leer_csv()


@pytest.fixture(scope="module")
def fuente(datos):
    return {(d.serie, d.mes): d.precio for d in datos}


@pytest.fixture(scope="module")
def veredictos(datos):
    return revisar(datos)


@pytest.fixture(scope="module")
def por_clave(veredictos):
    return {(v.serie, v.mes): v for v in veredictos}


def test_hay_un_veredicto_completo_por_dato(fuente, veredictos):
    assert len(fuente) == len(veredictos) == 24959
    assert set(fuente) == {(v.serie, v.mes) for v in veredictos}
    for v in veredictos:
        assert (v.precio_base is None) == (v.estado == "apartada")
        assert bool(v.motivo) == bool(v.detalle) == (v.estado != "ok")


def test_el_orden_de_entrada_no_cambia_nada(datos, veredictos):
    revueltos = sorted(datos, key=lambda d: (d.precio, d.serie, d.mes))
    assert revisar(revueltos) == veredictos


@pytest.mark.parametrize(("serie_", "mes", "motivo"), [
    (FIDEO_LA_PAZ, "2018-09", "copia_de_otra_serie"),
    (FIDEO_LA_PAZ, "2019-02", "salto_sin_explicacion"),
    ("Sugar|Pound|Retail|Cobija", "2025-07", "copia_de_otra_serie"),
    ("Rice (good quality)|KG|Retail|Cochabamba City", "2020-01", "copia_de_otra_serie"),
    ("Milk (non-pasteurized)|L|Retail|Cobija", "2025-07", "copia_de_otra_serie"),
    (PAPA.format("KG", "Cobija"), "2018-09", "mezcla_de_productos"),
    ("Bread (wheat)|Unit|Retail|Trinidad", "2020-09", "salto_sin_explicacion"),
    ("Milk (non-pasteurized)|L|Retail|Trinidad", "2021-07", "salto_sin_explicacion"),
    (PAPA.format("11.5 KG", "Cochabamba City"), "2017-09", "salto_sin_explicacion"),
    ("Bread (wheat)|Unit|Retail|Tarija City", "2023-01", "unidad_no_comprobada"),
    (POLLO_LA_PAZ, "2025-12", "mes_repetido"),
])
def test_errores_reales_que_se_apartan(por_clave, serie_, mes, motivo):
    assert por_clave[serie_, mes].motivo == motivo


@pytest.mark.parametrize(("serie_", "mes", "unidad", "precio"), [
    (PAPA.format("KG", "Cochabamba City"), "2018-01", "arroba", "3.69"),
    (PAPA.format("KG", "Oruro City"), "2020-03", "kg", "3.53"),
    (PAPA.format("KG", "Oruro City"), "2020-04", "cuartilla", "3.50"),
    ("Wheat flour|KG|Retail|Sucre", "2022-06", "kg", "6.14"),
    ("Wheat flour|KG|Retail|Sucre", "2022-07", "cuartilla", "6.28"),
    ("Wheat flour|KG|Retail|La Paz City", "2022-07", "libra", "6.96"),
    ("Rice (Grano de Oro)|KG|Retail|Potosi", "2022-07", "cuartilla", "8.46"),
    (FIDEO.format("Pound", "Santa Cruz City"), "2021-05", "kg", "8.00"),
    (FIDEO_LA_PAZ, "2018-08", "libra", "8.59"),
    # Estas cuatro salieron de la unidad que declaran el INE y la FAO.
    (FIDEO.format("Pound", "Potosi"), "2021-05", "media cuartilla", "7.00"),
    (FIDEO.format("Pound", "Cobija"), "2021-05", "400 g", "12.50"),
    (PAPA.format("KG", "Santa Cruz City"), "2018-01", "3 libras", "4.60"),
    ("Milk (non-pasteurized)|L|Retail|Oruro City", "2022-07", "2 litros", "5.00"),
])
def test_unidades_reales(por_clave, serie_, mes, unidad, precio):
    v = por_clave[serie_, mes]
    assert (v.unidad_real, v.precio_base) == (unidad, Decimal(precio))


def test_se_conserva_el_alza_de_la_carne_en_todas_las_ciudades(por_clave):
    for ciudad in CIUDADES:
        antes = por_clave[RES + ciudad, "2024-07"].precio_base
        despues = por_clave[RES + ciudad, "2025-10"].precio_base
        assert despues / antes > Decimal("1.6"), ciudad
        for mes in meses("2024-07", 28):
            assert (por_clave[RES + ciudad, mes].estado == "ok") == (mes != "2025-12")


@pytest.mark.parametrize(("serie_", "mes"), [
    (POLLO_LA_PAZ, "2026-05"), (POLLO_LA_PAZ, "2026-06"),  # Oruro sube un mes después
    ("Meat (chicken, whole)|KG|Retail|Oruro City", "2026-06"),
    ("Eggs|Unit|Retail|La Paz City", "2026-06"),
    (PAPA.format("KG", "La Paz City"), "2019-11"),  # papa cara de fin de año
    (PAPA.format("KG", "Cochabamba City"), "2023-02"),
    (PAPA.format("KG", "Sucre"), "2026-10"),
    ("Potatoes (Dutch)|11.5 KG|Retail|Potosi", "2012-05"),  # papa barata de cosecha
    ("Bread (wheat)|Unit|Retail|Santa Cruz City", "2025-05"),
    ("Bread (wheat)|Unit|Retail|La Paz City", "2025-11"),
    ("Sugar|KG|Retail|Santa Cruz City", "2011-02"),  # el azúcar caro de 2011
])
def test_movimientos_reales_que_se_publican(por_clave, serie_, mes):
    assert por_clave[serie_, mes].estado != "apartada"


# --- Control de todo lo publicado -----------------------------------------------------------------

def copias_publicadas(fuente, veredictos):
    """Otra forma de buscar copias, con un límite más estricto que el de la regla."""
    publicadas = defaultdict(dict)
    for v in veredictos:
        if v.estado != "apartada":
            publicadas[v.serie][v.mes] = fuente[v.serie, v.mes]
    halladas = []
    for a, b in combinations(publicadas, 2):
        if a.split("|")[3] == b.split("|")[3]:
            continue
        iguales = [publicadas[a][m] for m in publicadas[a].keys() & publicadas[b].keys()
                   if publicadas[a][m] == publicadas[b][m] and publicadas[a][m] % Decimal("0.5")]
        # Los huevos y panes, de menos de 2 Bs, coinciden seguido con solo dos decimales.
        if len(iguales) >= 10 and len(set(iguales)) >= 4 and median(iguales) > 2:
            halladas.append((a, b, len(iguales)))
    return halladas


def desparejos(veredictos):
    """Meses en que la ciudad más cara cuesta demasiadas veces lo que la más barata."""
    precios = defaultdict(lambda: defaultdict(list))
    for v in veredictos:
        producto, _, tipo, ciudad = v.serie.split("|")
        if v.precio_base is not None and tipo == "Retail":
            precios[producto, v.mes][ciudad].append(v.precio_base)
    malos = set()
    for (producto, mes), ciudades in precios.items():
        if len(ciudades) >= 3:
            unicos = [median(p) for p in ciudades.values()]
            limite = 4 if producto.startswith("Potatoes") else Decimal("2.5")
            if max(unicos) / min(unicos) > limite:
                malos.add((producto, mes))
    return malos


def test_no_se_publica_ninguna_copia(fuente, veredictos):
    assert copias_publicadas(fuente, veredictos) == []


def test_los_precios_publicados_se_parecen_entre_ciudades(veredictos):
    assert desparejos(veredictos) == set()


# --- Cada regla hace falta ------------------------------------------------------------------------

def sin(regla):
    return tuple(r for r in REGLAS if r is not regla)


def test_sin_la_regla_del_mes_se_publica_diciembre_repetido(datos, veredictos):
    def de_diciembre(lista):
        return [v for v in lista if v.mes == "2025-12" and v.estado != "apartada"]
    assert not de_diciembre(veredictos)
    assert de_diciembre(revisar(datos, reglas=sin(regla_mes_repetido)))


def test_sin_la_regla_de_copia_se_publican_copias(datos, fuente):
    assert copias_publicadas(fuente, revisar(datos, reglas=sin(regla_copia)))


def test_sin_las_decisiones_los_precios_no_se_parecen(datos):
    assert len(desparejos(revisar(datos, reglas=sin(regla_decisiones)))) > 100


def test_sin_la_regla_de_salto_se_publica_un_pan_a_siete(datos):
    malos = desparejos(revisar(datos, reglas=sin(regla_salto)))
    assert ("Bread (wheat)", "2020-09") in malos


# --- datos/reglas_unidad.json ---------------------------------------------------------------------

def test_las_decisiones_estan_bien_escritas(fuente):
    cubiertos = Counter()
    for regla in leer_reglas():
        meses_de_la_serie = [mes for s, mes in fuente if s == regla["serie"]]
        assert ("unidad_real" in regla) != ("apartar" in regla)
        assert any(c.isdigit() for c in regla["evidencia"]), "la evidencia lleva cifras"
        if "unidad_real" in regla:
            assert regla["unidad_real"] in CONTENIDO
            assert regla["unidad_real"] != ETIQUETAS[regla["serie"].split("|")[1]]
        for desde, hasta in regla["tramos"]:
            tocados = [m for m in meses_de_la_serie if desde <= m <= (hasta or "9999-12")]
            assert tocados, (regla["serie"], desde)
            cubiertos.update((regla["serie"], m) for m in tocados)
    assert max(cubiertos.values()) == 1, "dos decisiones sobre el mismo dato"


def test_cada_conversion_acerca_el_precio_al_de_las_otras_ciudades(fuente, veredictos):
    publicados = defaultdict(list)
    for v in veredictos:
        if v.estado != "apartada":
            producto, _, tipo, ciudad = v.serie.split("|")
            publicados[producto.split(" (")[0], tipo, v.mes].append((ciudad, v.precio_base))

    def lejos(precio, otras):
        veces = precio / median(otras)
        return max(veces, 1 / veces)

    antes, ahora = defaultdict(list), defaultdict(list)
    for v in veredictos:
        if v.estado != "convertida":
            continue
        producto, etiqueta, tipo, ciudad = v.serie.split("|")
        if CONTENIDO[ETIQUETAS[etiqueta]] == CONTENIDO[v.unidad_real]:
            continue  # el pan de Potosí: de «KG» a unidad el número no cambia
        if v.unidad_real == "400 g":
            continue  # Cobija es más cara que el resto; esta unidad la confirma el INE
        otras = [p for c, p in publicados[producto.split(" (")[0], tipo, v.mes] if c != ciudad]
        if len(otras) >= 3:
            con_etiqueta = a_unidad_base(fuente[v.serie, v.mes], ETIQUETAS[etiqueta])
            antes[v.serie].append(lejos(con_etiqueta, otras))
            ahora[v.serie].append(lejos(v.precio_base, otras))
    assert len(ahora) >= 20
    for nombre in ahora:
        assert median(ahora[nombre]) < Decimal("1.6"), nombre
        assert median(ahora[nombre]) < median(antes[nombre]), nombre


def test_las_cifras_de_la_evidencia_salen_del_archivo(fuente):
    def razones(a, b, hasta="9999-12"):
        return [fuente[b, mes] / precio for (s, mes), precio in fuente.items()
                if s == a and (b, mes) in fuente and mes <= hasta]

    for ciudad in ("Oruro City", "Santa Cruz City", "Tarija City", "Trinidad"):
        iguales = razones(FIDEO.format("Pound", ciudad), FIDEO.format("KG", ciudad))
        assert len(iguales) == 30 and set(iguales) == {1}
    cobija = razones(FIDEO.format("Pound", "Cobija"), FIDEO.format("KG", "Cobija"))
    assert len(cobija) == 30 and all(abs(r - Decimal("2.5")) < Decimal("0.06") for r in cobija)
    oruro = razones(PAPA.format("KG", "Oruro City"), PAPA.format("Cuartilla", "Oruro City"),
                    "2017-12")
    assert abs(median(oruro) - CONTENIDO["cuartilla"]) < Decimal("0.01")
    santa_cruz = razones(PAPA.format("Pound", "Santa Cruz City"),
                         PAPA.format("KG", "Santa Cruz City"), "2020-08")
    assert round(median(santa_cruz), 2) == 3
    for ciudad, iguales, comunes in (("Cochabamba City", 29, 30), ("La Paz City", 37, 41),
                                     ("Sucre", 39, 41)):
        r = razones(PAPA.format("KG", ciudad), PAPA.format("11.5 KG", ciudad))
        assert (r.count(1), len(r)) == (iguales, comunes)


def test_la_papa_de_cobija_parece_un_promedio_con_la_de_sucre(fuente, veredictos):
    """Si mezcla = (cobija + sucre) / 2, despejar cobija da un precio por kilo creíble y parejo."""
    cobija, sucre = PAPA.format("KG", "Cobija"), PAPA.format("KG", "Sucre")
    despejados = [2 * fuente[cobija, v.mes] - fuente[sucre, v.mes] for v in veredictos
                  if v.serie == cobija and v.motivo == "mezcla_de_productos"]
    assert len(despejados) == 61
    assert 6 < min(despejados) and max(despejados) < 10


# --- Página y documento ---------------------------------------------------------------------------

def test_casos_para_la_pagina(datos, veredictos):
    casos = casos_para_la_pagina(datos, veredictos)
    assert 4 <= len(casos) <= 6
    for caso in casos:
        assert set(caso) == {"titulo", "detalle", "producto", "ciudad", "datos", "ejemplo"}
        ejemplo = caso["ejemplo"]
        assert set(ejemplo) == {"meses", "fuente", "otra", "etiqueta_fuente", "etiqueta_otra"}
        assert len(ejemplo["meses"]) == len(ejemplo["fuente"]) == len(ejemplo["otra"])
        assert None not in ejemplo["fuente"] + ejemplo["otra"]
        assert caso["datos"] > 0 and "{" not in caso["detalle"]
    assert casos[0]["ejemplo"]["fuente"][1] == casos[0]["ejemplo"]["otra"][1] == 15.8


def test_un_caso_que_no_esta_en_los_datos_no_se_muestra():
    assert casos_para_la_pagina([], []) == []


def test_la_tabla_del_documento_esta_al_dia(veredictos):
    documento = Path(__file__).parent.parent / "docs" / "CALIDAD.md"
    texto = documento.read_text(encoding="utf-8")
    assert [f for f in tabla_por_serie(veredictos) if f not in texto] == []
