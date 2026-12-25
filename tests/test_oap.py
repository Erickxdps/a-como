from datetime import date, timedelta
from decimal import Decimal

import pytest

from calidad.diarios import DIA_MEZCLADO, LEJOS_DE_LO_CERCANO, SIN_COMPARACION, revisar_dias_sin_meses
from precios.models import PrecioDeMercado
from recoleccion import mercado, oap
from recoleccion.constancia import ArchivoRaro

from .conftest import entra_oap, entra_siip, historia_mayorista

CIUDADES = ["el-alto", "cochabamba", "santa-cruz"]


def visor(*filas, cabecera="fecha,departamento,producto,unidad_medida,precio"):
    return "\ufeff".encode() + "\n".join([cabecera, *filas]).encode()


TOMATE = "24/12/2026,LA PAZ,Tomate Perita Híbrido (Mediano),1 Lb.,3.17"


def test_lo_que_la_fuente_llama_la_paz_se_mide_en_el_alto():
    assert oap.leer_csv(visor(TOMATE)) == [("tomate", "el-alto", "dia", date(2026, 12, 24), Decimal("3.17"))]


def test_un_cero_es_sin_dato_y_un_producto_nuevo_espera_al_catalogo():
    filas = [TOMATE, TOMATE.replace("LA PAZ", "COCHABAMBA").replace("3.17", "0"), TOMATE.replace("Tomate Perita", "Rúcula")]
    assert len(oap.leer_csv(visor(*filas))) == 1


@pytest.mark.parametrize(
    "contenido, motivo",
    [
        (visor(TOMATE.replace("1 Lb.", "1 Kg.")), "la unidad ahora es"),
        (visor(TOMATE.replace("LA PAZ", "ORURO")), "Ciudad"),
        (visor(TOMATE.replace("24/12/2026", "2026-12-24")), "Fila 2"),
        (visor(TOMATE.replace("3.17", "tres")), "Fila 2"),
        (visor(TOMATE, cabecera="fecha,ciudad,producto,unidad,precio"), "columnas"),
        (b"<html>En mantenimiento</html>", "columnas"),
        (visor(), "no trae precios"),
    ],
)
def test_si_el_archivo_cambio_se_da_cuenta(contenido, motivo):
    with pytest.raises(ArchivoRaro, match=motivo):
        oap.leer_csv(contenido)


def semana(precio, producto="tomate", dias=6, desde=date(2026, 12, 14)):
    return [(producto, c, "dia", str(desde + timedelta(days=i)), precio) for i in range(dias) for c in CIUDADES]


def test_se_guarda_por_libra_y_por_kilo(db):
    entra_oap(semana("2.30"))
    p = PrecioDeMercado.objects.get(ciudad__slug="el-alto", fecha="2026-12-14")
    assert (p.producto.tipo, p.precio_venta, p.precio_base) == ("minorista", Decimal("2.30"), Decimal(5))


def test_el_historial_crece_aunque_la_fuente_solo_muestre_seis_dias(db):
    entra_oap(semana("3"))
    rec = entra_oap(semana("3.20", desde=date(2026, 12, 20)))
    assert (rec.nuevos, PrecioDeMercado.objects.count()) == (18, 36)
    assert len(mercado.leer(mercado.copia("oap"))) == 36


def test_las_dos_fuentes_diarias_no_se_mezclan(db):
    """El pollo esta en las dos con el mismo nombre corto."""
    entra_siip(historia_mayorista())
    entra_oap(semana("23", "pollo"))
    assert {k[2] for k in mercado.guardado("oap")} == {"dia"} and len(mercado.guardado("oap")) == 18
    assert {k[2] for k in mercado.guardado("siip")} == {"mes"}


def _dias(**cambios):
    datos = {("tomate", c, date(2026, 12, d)): Decimal(3) for c in CIUDADES for d in range(14, 20)}
    return datos | {("tomate", c.replace("_", "-"), date(2026, 12, 19)): Decimal(v) for c, v in cambios.items()}


def test_un_precio_disparado_se_aparta_y_un_alza_normal_no():
    assert revisar_dias_sin_meses(_dias(el_alto="30")) == {("tomate", "el-alto", date(2026, 12, 19)): LEJOS_DE_LO_CERCANO}
    assert revisar_dias_sin_meses(_dias(el_alto="5")) == {}


def test_si_se_disparan_todos_el_mismo_dia_se_aparta_el_dia():
    assert set(revisar_dias_sin_meses(_dias(el_alto="30", cochabamba="30", santa_cruz="30")).values()) == {DIA_MEZCLADO}


def test_el_primer_dia_sin_nada_que_comparar_no_se_publica():
    assert set(revisar_dias_sin_meses({("tomate", "el-alto", date(2026, 12, 19)): Decimal(3)}).values()) == {SIN_COMPARACION}


def test_api_y_pagina_traen_los_dias_al_por_menor(client, con_precios):
    entra_oap(semana("23.38", "pollo"))
    r = client.get("/api/v1/mercado/?tipo=minorista&producto=pollo&ciudad=el-alto").json()
    assert (r["count"], r["results"][0]["fecha"], r["results"][0]["precio_venta"]) == (6, "2026-12-19", "23.38")
    assert client.get("/api/v1/mercado/?tipo=otro").status_code == 400
    m = client.get("/api/v1/instantanea/").json()["minorista_diario"]
    assert (m["ultimo_dia"], len(m["series"]), m["productos"][0]["equivalente"]) == ("2026-12-19", 3, "pollo")
    assert m["series"][0]["meses"] == [] and m["series"][0]["dias"][-1] == ["2026-12-19", 23.38]
