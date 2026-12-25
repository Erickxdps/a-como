"""Pruebas de la revisión de datos: casos hechos a mano, casos reales y control de todo el archivo."""

import json
from collections import Counter, defaultdict
from dataclasses import replace
from decimal import Decimal
from itertools import combinations
from pathlib import Path
from statistics import median

import pytest

from calidad import Dato, casos_para_la_pagina, oficial, revisar
from calidad.historia import repetir
from calidad.informe import tabla_por_serie
from calidad.modelo import CONTENIDO, ETIQUETAS, a_unidad_base, familia, numero_de_mes
from calidad.revision import (
    REGLAS,
    leer_decisiones,
    regla_copia,
    regla_decisiones,
    regla_fuente_original,
    regla_mes_repetido,
    regla_salto,
)

FIDEO_LA_PAZ = "Noodles (short)|Pound|Retail|La Paz City"
POLLO_LA_PAZ = "Meat (chicken, whole)|KG|Retail|La Paz City"
RES = "Meat (beef, chops with bones)|KG|Retail|"
PAPA = "Potatoes (Irish, imilla)|{}|Retail|{}"
FIDEO = "Noodles (short)|{}|Retail|{}"
CATALOGO = json.loads((Path(__file__).parent.parent / "datos" / "catalogo.json").read_text(encoding="utf-8"))["pma"]
NOMBRE_CORTO = {nombre: p["slug"] for p in CATALOGO["productos"] for nombre in p["fuente"]}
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


@pytest.fixture
def original(monkeypatch):
    """Pone otra fuente original: original("Sucre", P0=[10, 11]) son los precios de P0 desde 2020-01."""
    def poner(ciudad, contenido=1, **precios):
        desde = numero_de_mes("2020-01")
        series = [oficial.Original("INE", p, Decimal(contenido), {desde + i: Decimal(str(v)) for i, v in enumerate(lista)})
                  for p, lista in precios.items()]
        monkeypatch.setattr(oficial, "originales", lambda: defaultdict(list, {ciudad: series}))
        monkeypatch.setattr(oficial, "NOMBRES", {p: {p} for p in precios})
    return poner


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


# --- Regla 1: decisiones de una persona -----------------------------------------------------------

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


@pytest.mark.parametrize(("ahora", "estados"), [(115, {"convertida"}), (118, {"convertida"}), (10, {"apartada"})])
def test_una_decision_vale_mientras_la_fuente_no_cambie_los_precios_que_se_vieron(ahora, estados):
    decision = {"serie": "Papa|KG|Retail|Sucre", "tramos": [["2020-01", None]], "unidad_real": "arroba",
                "visto": {"2020-01": "115"}, "evidencia": "INE"}
    veredictos = revisar(serie("Papa", "Sucre", [ahora] * 3), decisiones=[decision])
    assert {v.estado for v in veredictos} == estados
    assert {v.motivo for v in veredictos} <= {"etiqueta_equivocada", "decision_por_revisar"}


def test_una_decision_puede_decir_que_era_otro_producto():
    datos = serie("Maize (yellow)", "Oruro City", [3, 3], unidad="Pound")
    decision = {"serie": datos[0].serie, "tramos": [["2020-02", None]],
                "producto_real": "mote", "unidad_real": "250 g", "evidencia": "es mote"}
    antes, despues = revisar(datos, decisiones=[decision])
    assert (antes.producto_real, antes.unidad_real, antes.motivo) == ("", "libra", "")
    assert (despues.producto_real, despues.precio_base, despues.detalle) == ("mote", 12, "es mote")
    solo_nombre, = revisar(datos[1:], decisiones=[{k: v for k, v in decision.items() if k != "unidad_real"}])
    assert (solo_nombre.estado, solo_nombre.motivo) == ("ok", "otro_producto")


# --- Regla 2: lo que publicó la fuente original ---------------------------------------------------

def varias(cuantas, precios, ciudad="Sucre"):
    return [d for i in range(cuantas) for d in serie(f"P{i}", ciudad, precios(i))]


def test_un_mes_que_trae_los_precios_de_otro_se_aparta_entero(original):
    """En marzo la base repite abril: el INE publicó otra cosa en 4 de los 4 productos comparables."""
    base = varias(5, lambda i: [10 + i, 11 + i, 13 + i, 13 + i, 14 + i, 15 + i])
    original("Sucre", **{f"P{i}": [10 + i, 11 + i, 12 + i, 13 + i, 14 + i, 15 + i] for i in range(4)})
    apartados = motivos(revisar(base, decisiones=[]))
    assert set(apartados) == {(f"P{i}|KG|Retail|Sucre", "2020-03") for i in range(5)}, "también el que no se compara"
    assert set(apartados.values()) == {"precios_de_otro_mes"}


def test_un_precio_suelto_que_no_es_el_publicado(original):
    base = serie("P0", "Sucre", [10, 10, 10, 13, 10, 10.4, 10])
    original("Sucre", P0=[10] * 7)
    apartado, = [v for v in revisar(base, decisiones=[]) if v.estado == "apartada"]
    assert (apartado.mes, apartado.motivo) == ("2020-04", "distinto_del_original"), "10,40 puede ser una corrección"
    assert "publicó 10" in apartado.detalle


def test_un_precio_que_la_base_ya_paso_a_kilos_no_es_distinto(original):
    """El INE publica 28,75 la cuartilla; la base trae a veces 28,75 y a veces 10 el kilo."""
    base = serie("P0", "Sucre", [28.75, 28.75, 28.75, 10, 28.75, 28.75])
    cuartilla = {"serie": base[0].serie, "unidad_real": "cuartilla", "evidencia": "2,875 kilos",
                 "tramos": [["2020-01", "2020-03"], ["2020-05", "2020-06"]]}
    original("Sucre", contenido="2.875", P0=[28.75] * 6)
    assert {v.precio_base for v in revisar(base, decisiones=[cuartilla])} == {Decimal(10)}


def test_una_serie_que_no_se_parece_a_la_original_no_se_juzga(original):
    original("Sucre", P0=[20] * 7)
    assert not motivos(revisar(serie("P0", "Sucre", [10] * 7), decisiones=[]))


# --- Regla 3: mes repetido ------------------------------------------------------------------------

REPETIDO = [10, 11, 11, 12]  # el segundo o el tercero está mal


def test_si_un_mes_se_repite_y_no_se_sabe_cual_esta_mal_salen_los_dos():
    apartados = motivos(revisar(varias(7, lambda i: [p + i for p in REPETIDO]), decisiones=[]))
    assert set(apartados.values()) == {"mes_repetido"}
    assert {mes for _, mes in apartados} == {"2020-02", "2020-03"} and len(apartados) == 14


def test_de_dos_meses_repetidos_se_queda_el_que_confirma_la_fuente_original(original):
    original("Sucre", **{f"P{i}": [10 + i, 11 + i] for i in range(8)})
    apartados = motivos(revisar(varias(8, lambda i: [p + i for p in REPETIDO]), decisiones=[]))
    assert {mes for _, mes in apartados} == {"2020-03"}


@pytest.mark.parametrize("datos", [
    varias(8, lambda i: [10 + i, 10 + i + (i % 3 == 0)]),  # algunos precios no se mueven
    varias(6, lambda i: [10 + i, 10 + i]),  # con pocos productos puede ser casualidad
])
def test_repeticiones_que_son_normales(datos):
    assert not motivos(revisar(datos, decisiones=[]))


# --- Regla 4: copia -------------------------------------------------------------------------------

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


# --- Regla 5: salto suelto ------------------------------------------------------------------------

LLANO = [10] * 6


def test_un_salto_que_vuelve_se_aparta():
    veredictos = revisar(serie("Sugar", "Sucre", [*LLANO, 30, *LLANO]), decisiones=[])
    assert motivos(veredictos) == {("Sugar|KG|Retail|Sucre", "2020-07"): "salto_sin_explicacion"}


def test_un_alza_que_se_queda_no_se_toca():
    assert not motivos(revisar(serie("Sugar", "Sucre", [*LLANO, *[17] * 6]), decisiones=[]))


@pytest.mark.parametrize("corrido", [0, 1])
def test_un_pico_con_respaldo_de_otra_ciudad_se_queda(corrido):
    datos = serie("Sugar", "Sucre", [*LLANO, 17, *LLANO])
    assert motivos(revisar(datos, decisiones=[]))
    datos += serie("Sugar", "Potosi", [*LLANO, *[10] * corrido, 14, *LLANO])
    assert not motivos(revisar(datos, decisiones=[]))


def test_el_respaldo_tiene_que_ser_para_el_mismo_lado():
    datos = serie("Sugar", "Sucre", [*LLANO, 30, *LLANO])
    datos += serie("Sugar", "Potosi", [*LLANO, 3, *LLANO])
    assert len(motivos(revisar(datos, decisiones=[]))) == 2


def test_cada_producto_real_se_compara_solo_con_sus_propios_meses():
    """El arroz pasa a ser de otra clase en julio: el cambio de precio no es un salto, el pico de octubre si."""
    otro = {"serie": "Rice|KG|Retail|Sucre", "producto_real": "arroz-de-primera", "evidencia": "INE",
            "tramos": [["2020-07", None]]}
    veredictos = revisar(serie("Rice", "Sucre", [*LLANO, 20, 20, 20, 60, 20, 20, 20]), decisiones=[otro])
    assert motivos(veredictos) == {("Rice|KG|Retail|Sucre", "2020-10"): "salto_sin_explicacion"}


def test_en_los_extremos_de_la_serie_se_exige_un_salto_mayor():
    assert not motivos(revisar(serie("Sugar", "Sucre", [18, *LLANO, 18]), decisiones=[]))
    assert sorted(motivos(revisar(serie("Sugar", "Sucre", [21, *LLANO, 21]), decisiones=[])).items()) == [
        (("Sugar|KG|Retail|Sucre", "2020-01"), "salto_sin_explicacion"),
        (("Sugar|KG|Retail|Sucre", "2020-08"), "cambio_de_nivel"),
    ]


# --- Regla 6: otro nivel --------------------------------------------------------------------------

ARROBA = {"serie": "Sugar|KG|Retail|Sucre", "tramos": [["2020-01", None]], "unidad_real": "arroba", "evidencia": "INE"}


def test_un_cambio_de_unidad_no_vuelve_solo_aunque_se_quede():
    """De kilo a libra: siete meses apartados, y cuando la fuente lo arregla vuelve a publicarse."""
    apartados = motivos(revisar(serie("Sugar", "Sucre", [*LLANO, *[4.6] * 7, 10.5, 10.5]), decisiones=[]))
    assert sorted(mes for _, mes in apartados) == meses("2020-07", 7)
    assert set(apartados.values()) == {"cambio_de_nivel"}


def test_un_cambio_de_unidad_en_todas_las_ciudades_a_la_vez_no_pasa_por_un_alza():
    """En julio de 2022 la fuente cambió la unidad de cinco series el mismo mes."""
    datos = [d for c in ("Sucre", "Cobija", "Potosi") for d in serie("Sugar", c, [*LLANO, *[21] * 6])]
    apartados = motivos(revisar(datos, decisiones=[]))
    assert len(apartados) == 18 and set(apartados.values()) == {"cambio_de_nivel"}


@pytest.mark.parametrize("precios", [[*LLANO, 25, 25], [*LLANO, 17, *LLANO]], ids=["se queda", "vuelve"])
def test_un_precio_que_confirma_la_fuente_original_no_se_discute(original, precios):
    datos = serie("P0", "Sucre", precios)
    assert motivos(revisar(datos, decisiones=[]))
    original("Sucre", P0=precios)
    assert not motivos(revisar(datos, decisiones=[]))


@pytest.mark.parametrize(("precio", "se_publica"), [(115, False), (4.5, False), (21, True)])
def test_una_serie_que_recien_empieza_se_compara_con_las_otras_ciudades(precio, se_publica):
    datos = [d for c in ("Cobija", "Potosi", "Trinidad") for d in serie("Sugar", c, [10, 10, 10])]
    datos += serie("Sugar", "Sucre", [precio] * 3, desde="2020-02")  # el último mes ya no hay con quién comparar
    assert (not motivos(revisar(datos, decisiones=[]))) is se_publica


def test_si_la_fuente_corrige_una_etiqueta_no_se_convierte_otra_vez():
    tres_libras = {**ARROBA, "serie": "Sugar|KG|Retail|Potosi", "unidad_real": "3 libras"}
    datos = serie("Sugar", "Sucre", [*[115] * 6, 10, 10]) + serie("Sugar", "Potosi", [13.8] * 8)
    apartados = motivos(revisar(datos, decisiones=[ARROBA, tres_libras]))
    assert set(apartados.values()) == {"decision_por_revisar"}
    assert {clave[1] for clave in apartados} == {"2020-07", "2020-08"}
    assert len(apartados) == 4, "de 3 libras a kilo casi no se nota: sale porque esos meses corrigieron otra"


# --- El archivo real, hasta octubre de 2026 -------------------------------------------------------

@pytest.fixture(scope="module")
def fuente(datos):
    return {(d.serie, d.mes): d.precio for d in datos}


@pytest.fixture(scope="module")
def por_clave(veredictos):
    return {(v.serie, v.mes): v for v in veredictos}


def test_hay_un_veredicto_completo_por_dato(fuente, veredictos):
    assert len(fuente) == len(veredictos) == 24959
    assert set(fuente) == {(v.serie, v.mes) for v in veredictos}
    for v in veredictos:
        assert (v.precio_base is None) == (v.estado == "apartada")
        assert bool(v.motivo) == (v.estado != "ok" or bool(v.producto_real))
        assert v.detalle or not v.motivo, "todo lo que se toca lleva su explicación"


def test_el_orden_de_entrada_no_cambia_nada(datos, veredictos):
    revueltos = sorted(datos, key=lambda d: (d.precio, d.serie, d.mes))
    assert revisar(revueltos) == veredictos


@pytest.mark.parametrize(("serie_", "mes", "motivo"), [
    (FIDEO_LA_PAZ, "2018-09", "distinto_del_original"),
    (FIDEO_LA_PAZ, "2021-07", "copia_de_otra_serie"),
    ("Sugar|Pound|Retail|Cobija", "2025-07", "copia_de_otra_serie"),
    ("Rice (good quality)|KG|Retail|Cochabamba City", "2020-01", "copia_de_otra_serie"),
    ("Milk (non-pasteurized)|L|Retail|Cobija", "2025-07", "copia_de_otra_serie"),
    (PAPA.format("KG", "Cobija"), "2018-09", "mezcla_de_productos"),
    ("Bread (wheat)|Unit|Retail|Trinidad", "2020-09", "distinto_del_original"),
    ("Milk (non-pasteurized)|L|Retail|Trinidad", "2021-07", "distinto_del_original"),
    (PAPA.format("11.5 KG", "Cochabamba City"), "2017-09", "distinto_del_original"),
    ("Bread (wheat)|Unit|Retail|Tarija City", "2023-01", "unidad_no_comprobada"),
    (RES + "Cochabamba City", "2020-02", "salto_sin_explicacion"),
    # Meses enteros que no son los de su fecha.
    (POLLO_LA_PAZ, "2025-11", "precios_de_otro_mes"),
    ("Meat (chicken, whole)|KG|Retail|Santa Cruz City", "2026-07", "precios_de_otro_mes"),
    ("Eggs|Unit|Retail|Cochabamba City", "2026-01", "precios_de_otro_mes"),
    ("Eggs|Unit|Retail|Cobija", "2016-05", "mes_repetido"),
    # El INE publicó 16,32 y 0,67.
    ("Meat (chicken, whole)|KG|Retail|Cochabamba City", "2026-01", "distinto_del_original"),
    ("Bread (wheat)|Unit|Retail|Sucre", "2026-09", "distinto_del_original"),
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


@pytest.mark.parametrize(("serie_", "mes", "producto"), [
    (RES + "Tarija City", "2021-05", ""),
    (RES + "Tarija City", "2021-06", "carne-de-res-pulpa"),
    (RES + "La Paz City", "2026-10", ""),
    ("Maize (yellow)|Pound|Retail|Oruro City", "2026-10", "mote"),
    ("Rice (long grain)|KG|Retail|Sucre", "2017-12", ""),
    ("Rice (long grain)|KG|Retail|Sucre", "2018-01", "arroz-de-primera"),
    ("Rice (medium grain)|KG|Retail|Trinidad", "2020-01", "arroz-de-segunda"),
    (PAPA.format("KG", "Trinidad"), "2020-01", "papa-holandesa"),
    (PAPA.format("KG", "Potosi"), "2025-12", "papa-imilla-negra"),
    (PAPA.format("KG", "Potosi"), "2026-01", ""),
])
def test_productos_que_la_base_llama_con_otro_nombre(por_clave, serie_, mes, producto):
    assert por_clave[serie_, mes].producto_real == producto


def test_se_conserva_el_alza_de_la_carne_en_todas_las_ciudades(por_clave):
    for ciudad in CIUDADES:
        antes, despues = por_clave[RES + ciudad, "2024-07"], por_clave[RES + ciudad, "2025-12"]
        assert antes.producto_real == despues.producto_real
        assert despues.precio_base / antes.precio_base > Decimal("1.6"), ciudad
        tramo = [por_clave[RES + ciudad, mes] for mes in meses("2024-07", 18)]
        assert not [v for v in tramo if v.motivo in ("salto_sin_explicacion", "mes_repetido")]


@pytest.mark.parametrize(("serie_", "mes"), [
    (POLLO_LA_PAZ, "2026-05"), (POLLO_LA_PAZ, "2026-06"),  # Oruro sube un mes después
    ("Meat (chicken, whole)|KG|Retail|Oruro City", "2026-06"),
    ("Eggs|Unit|Retail|La Paz City", "2026-06"),
    (PAPA.format("KG", "La Paz City"), "2019-11"),  # papa cara de fin de año
    (PAPA.format("KG", "Cochabamba City"), "2023-02"),
    (PAPA.format("KG", "Sucre"), "2026-10"),
    ("Potatoes (Dutch)|11.5 KG|Retail|Potosi", "2012-05"),  # papa barata de cosecha
    ("Bread (wheat)|Unit|Retail|Santa Cruz City", "2025-05"),
    ("Bread (wheat)|Unit|Retail|La Paz City", "2025-12"),  # noviembre repetía este mes, que es el bueno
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
            precios[v.producto_real or NOMBRE_CORTO.get(producto, producto), v.mes][ciudad].append(v.precio_base)
    malos = set()
    for (producto, mes), ciudades in precios.items():
        if len(ciudades) >= 3:
            unicos = [median(p) for p in ciudades.values()]
            # La papa sube y baja con cada cosecha, y el pan no es del mismo tamaño en todas las ciudades.
            limite = 4 if producto.startswith("papa") or producto == "pan" else Decimal("2.5")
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


def publicados(veredictos):
    return {(v.serie, v.mes) for v in veredictos if v.estado != "apartada"}


def test_sin_la_fuente_original_se_pierde_diciembre_y_se_publica_un_pollo_falso(datos, veredictos):
    diciembre, falso = (POLLO_LA_PAZ, "2025-12"), ("Meat (chicken, whole)|KG|Retail|Cochabamba City", "2026-01")
    bien, sin_original = publicados(veredictos), publicados(revisar(datos, reglas=sin(regla_fuente_original)))
    assert diciembre in bien and falso not in bien
    assert diciembre not in sin_original and falso in sin_original


def test_sin_la_regla_del_mes_se_publica_un_mes_repetido(datos, veredictos):
    mayo = ("Eggs|Unit|Retail|Cobija", "2016-05")
    assert mayo not in publicados(veredictos)
    assert mayo in publicados(revisar(datos, reglas=sin(regla_mes_repetido)))


def test_sin_la_regla_de_copia_se_publican_copias(datos, fuente):
    assert copias_publicadas(fuente, revisar(datos, reglas=sin(regla_copia)))


def test_sin_las_decisiones_los_precios_no_se_parecen(datos):
    assert len(desparejos(revisar(datos, reglas=sin(regla_decisiones)))) > 100


def test_sin_la_regla_de_salto_se_publica_una_carne_a_mitad_de_precio(datos, veredictos):
    carne = (RES + "Cochabamba City", "2020-02")
    assert carne not in publicados(veredictos)
    assert carne in publicados(revisar(datos, reglas=sin(regla_salto)))


# --- Los meses que vienen, cuando todavía no hay fuente original para comparar --------------------

@pytest.fixture
def futuro(datos):
    """Revisa tres meses más, parecidos a octubre de 2026. `cambio` simula lo que haga la fuente con sus números."""
    recientes = [d for d in datos if d.mes >= "2025-01"]

    def revisar_futuro(cambio=lambda d: d.precio):
        nuevos = [replace(d, mes=mes, precio=round(cambio(d) * Decimal(alza), 2))
                  for mes, alza in (("2026-11", "1.01"), ("2026-12", "1.03"), ("2027-01", "1.05"))
                  for d in datos if d.mes == "2026-10" and d.tipo == "Retail"]
        return [v for v in revisar(recientes + nuevos, original_antes_de="2026-11") if v.mes > "2026-10"]
    return revisar_futuro


def test_los_meses_normales_se_publican_todos(futuro):
    veredictos = futuro()
    assert len(veredictos) > 250 and not motivos(veredictos)


def test_si_la_fuente_corrige_todas_las_etiquetas_no_se_publica_ni_un_precio_falso(futuro, por_clave):
    def corregir(d):
        return d.precio * CONTENIDO[ETIQUETAS[d.unidad]] / CONTENIDO[por_clave[d.serie, d.mes].unidad_real]

    for v in futuro(corregir):
        etiqueta = ETIQUETAS[v.serie.split("|")[1]]
        convertida = CONTENIDO[por_clave[v.serie, "2026-10"].unidad_real] != CONTENIDO[etiqueta]
        assert (v.estado == "apartada") is convertida, v


@pytest.mark.parametrize("contenido", ["0.46", "2.875", "11.5"])
@pytest.mark.parametrize("danada", [
    POLLO_LA_PAZ, RES + "Santa Cruz City", PAPA.format("KG", "Sucre"), "Eggs|Unit|Retail|Potosi",
])
def test_si_una_serie_cambia_de_unidad_sin_avisar_queda_apartada(futuro, danada, contenido):
    veredictos = futuro(lambda d: d.precio * Decimal(contenido) if d.serie == danada else d.precio)
    assert {serie_ for serie_, _ in motivos(veredictos)} == {danada} and len(motivos(veredictos)) == 3


def test_repetir_la_historia_mes_a_mes(datos):
    """Noviembre de 2025 traía los precios de diciembre: al llegar no se nota, después sí."""
    publicados, salen_despues, de_mas = repetir(datos, "2025-10", "2025-12")
    assert publicados == 256
    assert salen_despues == {"precios_de_otro_mes": 88, "distinto_del_original": 2}
    assert de_mas == {"mes_repetido": 8}, "Cobija repite noviembre, y al llegar no se sabe cuál de los dos está mal"


# --- datos/decisiones.json ------------------------------------------------------------------------

def test_las_decisiones_estan_bien_escritas(fuente):
    cubiertos, productos = Counter(), {p["slug"] for p in CATALOGO["productos"]}
    for decision in leer_decisiones():
        assert ("apartar" in decision) != bool({"unidad_real", "producto_real"} & decision.keys())
        assert any(c.isdigit() for c in decision["evidencia"]), "la evidencia lleva cifras"
        assert len(decision["evidencia"]) <= 400, "es lo que cabe en la base"
        assert decision.get("producto_real") in productos | {None}
        if "apartar" not in decision:
            assert decision["visto"], "sin esto no se nota si la fuente cambia sus números"
            assert all(fuente[decision["serie"], mes] == Decimal(precio) for mes, precio in decision["visto"].items())
        if "unidad_real" in decision:
            assert decision["unidad_real"] in CONTENIDO
            assert decision["unidad_real"] != ETIQUETAS[decision["serie"].split("|")[1]]
        meses_de_la_serie = [mes for s, mes in fuente if s == decision["serie"]]
        for desde, hasta in decision["tramos"]:
            tocados = [m for m in meses_de_la_serie if desde <= m <= (hasta or "9999-12")]
            assert tocados, (decision["serie"], desde)
            for que in {"apartar", "unidad_real", "producto_real"} & decision.keys():
                cubiertos.update((decision["serie"], m, que) for m in tocados)
    assert max(cubiertos.values()) == 1, "dos decisiones sobre lo mismo"
    assert not [c for c in cubiertos if c[2] != "apartar" and (*c[:2], "apartar") in cubiertos], "o se corrige o se aparta"


def test_cada_cambio_de_nombre_se_apoya_en_la_fuente_original(veredictos):
    """En esos meses el precio publicado es el que el INE o la FAO dan para ese producto en esa ciudad."""
    coincide = defaultdict(list)
    for v in veredictos:
        if v.estado != "apartada" and v.producto_real in oficial.NOMBRES:
            n = numero_de_mes(v.mes)
            originales = [o.precios[n] / o.contenido for o in oficial.originales()[v.serie.split("|")[3]]
                          if n in o.precios and o.producto in oficial.NOMBRES[v.producto_real]]
            if originales:
                coincide[v.serie, v.producto_real].append(any(abs(v.precio_base / p - 1) < 0.01 for p in originales))
    assert len(coincide) >= 15
    for clave, meses_ in coincide.items():
        assert len(meses_) >= 9 and meses_.count(False) <= max(1, 0.03 * len(meses_)), clave


def test_cada_conversion_acerca_el_precio_al_de_las_otras_ciudades(fuente, veredictos):
    parecidos = defaultdict(list)
    for v in veredictos:
        if v.estado != "apartada":
            producto, _, tipo, ciudad = v.serie.split("|")
            parecidos[familia(producto), tipo, v.mes].append((ciudad, v.precio_base))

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
        otras = [p for c, p in parecidos[familia(producto), tipo, v.mes] if c != ciudad]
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
    assert len(casos) == 6
    for caso in casos:
        assert set(caso) == {"titulo", "detalle", "producto", "ciudad", "datos", "ejemplo"}
        assert caso["datos"] > 0 and "{" not in caso["detalle"]
        ejemplo = caso["ejemplo"]
        assert set(ejemplo) == {"meses", "fuente", "otra", "etiqueta_fuente", "etiqueta_otra", "marca"}
        pares = list(zip(ejemplo["fuente"], ejemplo["otra"], strict=True))
        assert len(pares) == len(ejemplo["meses"]) and None not in ejemplo["fuente"] + ejemplo["otra"]
        assert any((a == b) == (ejemplo["marca"] == "el mismo") for a, b in pares), "alguna fila lleva la marca"
    assert casos[2]["ejemplo"]["fuente"][2:4] == [20.94, 20.94] and casos[2]["ejemplo"]["otra"][2] == 24.7


def test_un_caso_que_no_esta_en_los_datos_no_se_muestra():
    assert casos_para_la_pagina([], []) == []


def test_la_tabla_del_documento_esta_al_dia(veredictos):
    documento = Path(__file__).parent.parent / "docs" / "CALIDAD.md"
    texto = documento.read_text(encoding="utf-8")
    assert [f for f in tabla_por_serie(veredictos) if f not in texto] == []
