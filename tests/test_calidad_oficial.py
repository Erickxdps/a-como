"""La limpieza contra la unidad que declaran el INE y la FAO, dato por dato."""

import pytest

from calidad import revisar
from calidad.informe import leer_csv
from calidad.oficial import _meses, comprobar


def test_lee_los_tramos_de_meses():
    assert list(_meses("2018-11:2019-01 2020-05")) == ["2018-11", "2018-12", "2019-01", "2020-05"]


@pytest.fixture(scope="module")
def resultado():
    datos = leer_csv()
    return comprobar(datos, revisar(datos))


def test_todo_lo_publicado_tiene_la_unidad_oficial(resultado):
    assert resultado["bien_publicados"] == resultado["publicados"]
    assert resultado["publicados"] > 0.95 * resultado["comparados"], "no vale acertar a fuerza de apartar todo"


def test_sin_la_limpieza_uno_de_cada_siete_estaria_mal(resultado):
    assert (resultado["comparados"], resultado["mal_en_la_fuente"]) == (12_393, 1_820)
