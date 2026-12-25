"""La unidad de cada precio publicado contra la que declaran el INE y la FAO, dato por dato."""

from collections import Counter

import pytest

from calidad.modelo import numero_de_mes
from calidad.oficial import comprobar, originales


def test_lee_las_series_originales():
    pollo, = [o for o in originales()["La Paz City"] if o.producto == "Carne de pollo entero"]
    assert str(pollo.precios[numero_de_mes("2025-11")]) == "24.70"
    assert len(originales()) == 9


@pytest.fixture(scope="module")
def resultado(datos, veredictos):
    return comprobar(datos, veredictos)


def test_todo_lo_publicado_tiene_la_unidad_oficial(resultado):
    assert resultado["bien_publicados"] == resultado["publicados"]
    assert resultado["publicados"] > 0.95 * resultado["comparados"], "no vale acertar a fuerza de apartar todo"


def test_sin_la_limpieza_uno_de_cada_siete_estaria_mal(resultado):
    assert (resultado["comparados"], resultado["mal_en_la_fuente"]) == (12_956, 1_831)


def test_los_meses_que_no_son_los_suyos_se_encuentran_solos(veredictos):
    """La exploracion a mano hallo noviembre de 2025 en las nueve ciudades y julio de 2026 en Santa Cruz."""
    solos = Counter(v.mes for v in veredictos if "no son los que publicaron" in v.detalle)
    assert solos == {"2025-11": 88, "2026-07": 12}
