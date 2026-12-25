import json

import pytest
from rest_framework.throttling import AnonRateThrottle

from precios.models import Precio

from .conftest import entra_pma, fila

pytestmark = pytest.mark.django_db


def test_precios_filtra_por_producto_ciudad_y_meses(client, con_precios):
    r = client.get("/api/v1/precios/?producto=pollo&ciudad=la-paz&desde=2025-01&hasta=2025-02").json()
    assert r["count"] == 2
    assert r["results"][0] == {
        "producto": "pollo", "ciudad": "la-paz", "mes": "2025-01", "precio": "15.20", "unidad": "kg",
        "variacion_anual": 8.6, "unidad_corregida": False,
    }


@pytest.mark.parametrize("mes", ["2025", "2025-13", "ayer", "2025-1", "2025-01-01"])
def test_un_mes_mal_escrito_avisa(client, con_precios, mes):
    assert client.get(f"/api/v1/precios/?desde={mes}").status_code == 400
    assert client.get(f"/api/v1/comparar/?producto=pollo&mes={mes}").status_code == 400
    assert client.get(f"/api/v1/precios.csv?desde={mes}").status_code == 400


def test_la_pagina_tiene_tope(client, con_precios):
    r = client.get("/api/v1/precios/?por_pagina=999999").json()
    assert len(r["results"]) == 47
    assert client.get("/api/v1/precios/?pagina=99").status_code == 404


def test_listar_no_consulta_por_cada_fila(client, con_precios, django_assert_num_queries):
    with django_assert_num_queries(2):
        client.get("/api/v1/precios/")


def test_comparar_ordena_y_mide_la_diferencia(client, con_precios):
    r = client.get("/api/v1/comparar/?producto=pollo").json()
    assert (r["mes"], r["unidad"]) == ("2025-12", "kg")
    assert [(c["puesto"], c["ciudad"], c["precio"], c["sobre_la_mas_barata"]) for c in r["ciudades"]] == [
        (1, "la-paz", "16.30", 0.0), (2, "oruro", "17.30", 6.1),
    ]
    marzo = client.get("/api/v1/comparar/?producto=pollo&mes=2025-03").json()
    assert [c["ciudad"] for c in marzo["ciudades"]] == ["la-paz"], "sin dato no se inventa"


def test_comparar_sin_producto_o_con_uno_que_no_existe(client, con_precios):
    assert client.get("/api/v1/comparar/").status_code == 400
    assert client.get("/api/v1/comparar/?producto=oro").status_code == 404
    assert client.get("/api/v1/comparar/?producto=%00").status_code == 404


def test_calidad_muestra_lo_senalado(client, con_precios):
    p = Precio.objects.first()
    p.estado, p.precio_base, p.motivo = "apartada", None, "salto_sin_explicacion"
    p.save()
    r = client.get("/api/v1/calidad/?estado=apartada").json()
    assert r["count"] == 1
    assert r["results"][0]["precio_fuente"] == "14.0000" and r["results"][0]["precio_base"] is None


def test_calidad_dice_que_producto_era(client, db):
    entra_pma(fila("2018-01", producto="Maize (yellow)", unidad="Pound", precio="3.69"))
    malo, = client.get("/api/v1/calidad/?producto=mote").json()["results"]
    assert (malo["producto"], malo["producto_real"], malo["motivo"]) == ("Maize (yellow)", "mote", "otro_producto")
    assert "INE" in malo["detalle"] and client.get("/api/v1/calidad/?producto=pollo").json()["count"] == 0


def test_instantanea_deja_los_huecos_como_huecos(client, con_precios):
    r = client.get("/api/v1/instantanea/")
    datos = json.loads(r.content)
    oruro = next(s for s in datos["series"] if s["ciudad"] == "oruro")
    assert oruro["desde"] == "2024-01" and len(oruro["precios"]) == 24
    assert oruro["precios"][14] is None and oruro["precios"][15] == 16.5
    assert [p["slug"] for p in datos["productos"]] == ["pollo"], "solo productos con datos"
    c = datos["calidad"]
    assert c["leidos"] == c["publicados"] + c["apartados"] + c["sin_usar"] == 47


def test_instantanea_dice_lo_que_la_fuente_trae_aunque_se_haya_apartado(client, con_precios):
    """Asi la pagina no le echa la culpa a la fuente de un precio que apartamos nosotros."""
    fuera = {"estado": "apartada", "precio_base": None, "motivo": "salto_sin_explicacion"}
    Precio.objects.filter(serie__ciudad__slug="oruro").update(**fuera)
    Precio.objects.filter(serie__ciudad__slug="la-paz", mes__gte="2025-11-01").update(**fuera)
    datos = client.get("/api/v1/instantanea/").json()
    paz, oruro = datos["series"]
    assert datos["ultimo_mes"] == "2025-10" and len(paz["precios"]) == 22
    assert (paz["hasta"], paz["apartados"]) == ("2025-12", 2)
    assert oruro == {"producto": "pollo", "ciudad": "oruro", "desde": None, "precios": [], "hasta": "2025-12",
                     "apartados": 23, "convertidos": 0, "renombrados": 0}


def test_instantanea_no_se_vuelve_a_mandar_si_no_cambio(client, con_precios):
    r = client.get("/api/v1/instantanea/")
    assert client.get("/api/v1/instantanea/", headers={"if-none-match": r["ETag"]}).status_code == 304


def test_instantanea_con_la_base_vacia(client, db):
    datos = client.get("/api/v1/instantanea/").json()
    assert datos["series"] == [] and datos["ultimo_mes"] is None


def test_csv(client, con_precios):
    r = client.get("/api/v1/precios.csv?ciudad=oruro", headers={"accept": "text/csv"})
    lineas = b"".join(r.streaming_content).decode("utf-8-sig").splitlines()
    assert lineas[0].startswith("producto,ciudad,mes") and len(lineas) == 24
    assert lineas[1] == "Pollo entero,Oruro,2024-01,15.00,kg,no"


@pytest.mark.parametrize("ruta", ["precios/", "precios.csv", "comparar/?producto=pollo"])
def test_el_limite_de_uso_no_se_esquiva_con_una_cabecera(client, con_precios, monkeypatch, ruta):
    monkeypatch.setattr(AnonRateThrottle, "THROTTLE_RATES", {"anon": "3/min"})
    codigos = [client.get(f"/api/v1/{ruta}", headers={"x-forwarded-for": f"10.0.0.{i}"}).status_code for i in range(4)]
    assert codigos == [200, 200, 200, 429]


@pytest.mark.parametrize(
    "ruta",
    ["ciudades", "productos", "mercado/productos", "precios", "mercado", "calidad", "recolecciones"],
)
def test_solo_se_puede_leer(client, con_precios, ruta):
    assert client.get(f"/api/v1/{ruta}/").status_code == 200
    for metodo in (client.post, client.put, client.delete):
        assert metodo(f"/api/v1/{ruta}/").status_code == 405


def test_el_esquema_se_genera_sin_avisos(client, db, capsys):
    r = client.get("/api/esquema/")
    assert r.status_code == 200 and b"/api/v1/comparar/" in r.content
    assert "Warning" not in capsys.readouterr().err
