import json
from datetime import date
from decimal import Decimal

import pytest

from calidad.diarios import DIA_MEZCLADO, LEJOS_DE_TODO, SIN_COMPARACION, revisar_dias, revisar_meses
from precios.models import PrecioDeMercado
from recoleccion import mercado, siip
from recoleccion.catalogo import CATALOGO
from recoleccion.constancia import ArchivoRaro
from recoleccion.descarga import NoSePudoBajar

from .conftest import CIUDADES, entra_siip, historia_mayorista

ARROZ = next(p for p in CATALOGO["siip"]["productos"] if p["slug"] == "arroz-de-segunda")


def pagina(titulo="Arroz de  segunda", datos=None, mes=12):
    """Una pagina con la misma forma que las del SIIP."""
    datos = datos if datos is not None else {
        "La Paz": {"qq.": {"mes-2019-1": 260, "mes-2026-11": 498.333, "dia-2026-17": 496.67, "dia-2026-18": None}},
        "Pando": {"qq.": {"dia-2026-3": 412}},
    }
    return f"<script>\nvar titulo = '{titulo}';\nvar maxMes = {mes};\nvar pivotData = {json.dumps(datos)};\n</script>"


# ---- leer una pagina ----

def test_lee_meses_y_dias():
    assert siip.leer_pagina(pagina(), ARROZ) == [
        ("arroz-de-segunda", "la-paz", "mes", date(2019, 1, 1), Decimal("260")),
        ("arroz-de-segunda", "la-paz", "mes", date(2026, 11, 1), Decimal("498.333")),
        ("arroz-de-segunda", "la-paz", "dia", date(2026, 12, 17), Decimal("496.67")),
        ("arroz-de-segunda", "cobija", "dia", date(2026, 12, 3), Decimal("412")),
    ]


@pytest.mark.parametrize(
    "html, motivo",
    [
        (pagina(titulo="Arroz de primera"), "Se esperaba"),
        ("<html>En mantenimiento</html>", "Se esperaba"),
        (pagina(datos={"La Paz": {"Kg.": {"mes-2019-1": 5}}}), "la unidad ahora es"),
        (pagina(datos={"Lima": {"qq.": {"mes-2019-1": 5}}}), "Ciudad"),
        (pagina(datos={}), "no trae precios"),
        (pagina(datos=[]), "no trae precios"),
        (pagina(datos={"La Paz": {"qq.": {"dia-2026-31": 5, "dia-2027-2": 5}}}), "dos anios"),
        (pagina().replace("pivotData", "otraCosa"), "ya no trae pivotData"),
    ],
)
def test_si_la_pagina_cambio_se_da_cuenta(html, motivo):
    with pytest.raises(ArchivoRaro, match=motivo):
        siip.leer_pagina(html, ARROZ)


def _paginas(fallan=()):
    titulos = {siip.direccion(p): p for p in CATALOGO["siip"]["productos"]}

    def bajar(url):
        p = titulos[url]
        if p["slug"] in fallan:
            raise NoSePudoBajar("respondio 500")
        return pagina(p["titulo"], {"La Paz": {p["unidad_fuente"]: {"mes-2026-11": 100}}}).encode()

    return bajar


def test_traer_espera_entre_paginas_y_aguanta_alguna_falla():
    pausas = []
    datos = mercado.leer(siip.traer(_paginas(fallan=["quinua", "maiz"]), pausas.append))
    assert len(datos) == 9 and pausas == [siip.PAUSA] * 10


def test_traer_se_rinde_si_fallan_varias():
    with pytest.raises(NoSePudoBajar, match="Fallaron varias"):
        siip.traer(_paginas(fallan=["quinua", "maiz", "pollo"]), lambda s: None)


@pytest.mark.parametrize(
    "fila",
    ["pollo,la-paz,mes,2026-01-01,0", "pollo,la-paz,mes,ayer,3", "pollo,la-paz,anio,2026-01-01,3", "pollo"],
)
def test_el_csv_se_revisa_fila_por_fila(fila):
    with pytest.raises(ArchivoRaro, match="Fila 2"):
        mercado.leer(f"producto,ciudad,periodo,fecha,precio\n{fila}\n".encode())


# ---- guardar ----

def test_guarda_por_kilo_y_por_unidad_de_venta(db):
    entra_siip(historia_mayorista("460", "arroz-de-segunda"))
    p = PrecioDeMercado.objects.first()
    assert (p.precio_venta, p.precio_base) == (Decimal(460), Decimal(10))


def test_los_dias_viejos_no_se_pierden_cuando_la_fuente_ya_no_los_muestra(con_mayorista):
    enero = [("pollo", c, "dia", "2027-01-04", "23") for c in CIUDADES]
    rec = entra_siip(enero)
    assert (rec.estado, rec.nuevos) == ("bien", 5)
    assert PrecioDeMercado.objects.filter(periodo="dia", fecha__month=12).count() == 15


def test_si_la_fuente_corrige_un_dia_se_actualiza(con_mayorista):
    rec = entra_siip([("pollo", "la-paz", "dia", "2026-12-03", "22.5")])
    assert rec.cambiados == 1
    assert PrecioDeMercado.objects.get(ciudad__slug="la-paz", fecha="2026-12-03").precio_base == Decimal("22.5")


def test_queda_anotado_que_productos_no_llegaron(con_mayorista):
    rec = entra_siip([("pollo", "la-paz", "dia", "2026-12-04", "22.5")])
    assert rec.estado == "bien" and rec.mensaje.startswith("Esta vez no llego: ")
    assert "quinua" in rec.mensaje and "pollo" not in rec.mensaje


def test_un_dia_que_todavia_no_llego_se_rechaza(con_mayorista):
    rec = entra_siip([("pollo", "la-paz", "dia", "2027-01-16", "22.5")])
    assert rec.estado == "fallo" and "2027-01-16" in rec.mensaje


def test_la_copia_devuelve_lo_mismo_que_entro(con_mayorista):
    guardado = mercado.guardado("siip")
    assert len(guardado) == 70
    assert mercado.leer(mercado.copia("siip")) == guardado


# ---- reglas de calidad ----

def _meses(**cambios):
    datos = {("pollo", c, date(2026, m, 1)): Decimal(20) for c in CIUDADES for m in range(1, 12)}
    return datos | {("pollo", c.replace("_", "-"), date(2026, 6, 1)): Decimal(v) for c, v in cambios.items()}


def test_un_mes_disparado_en_una_sola_ciudad_se_aparta():
    assert revisar_meses(_meses(la_paz="66")) == {("pollo", "la-paz", date(2026, 6, 1)): LEJOS_DE_TODO}


def test_un_alza_que_pasa_en_todas_las_ciudades_no_se_toca():
    assert revisar_meses(_meses(la_paz="50", el_alto="50", cochabamba="50", santa_cruz="50", oruro="50")) == {}


def test_sin_nada_contra_que_comparar_no_se_publica():
    assert list(revisar_meses({("pollo", "la-paz", date(2026, 6, 1)): Decimal(20)}).values()) == [SIN_COMPARACION]


def test_un_dia_no_se_compara_con_el_promedio_de_su_propio_mes():
    """Ese promedio ya trae mezclados los dias malos."""
    meses_ = {("pollo", "la-paz", date(2026, 11, 1)): Decimal(20), ("pollo", "la-paz", date(2026, 12, 1)): Decimal(90)}
    assert revisar_dias({("pollo", "la-paz", date(2026, 12, 2)): Decimal(21)}, meses_) == {}


def test_un_dia_no_se_compara_con_un_promedio_que_ya_se_aparto():
    meses_ = _meses() | {("pollo", "la-paz", date(2026, m, 1)): Decimal(90) for m in (10, 11)}
    dia = {("pollo", "la-paz", date(2026, 12, 1)): Decimal(21)}
    malos, apartados = siip.revisar(meses_, dia)
    assert ("pollo", "la-paz", date(2026, 11, 1)) in malos
    assert apartados == {}


def test_un_dia_con_muchos_datos_malos_se_aparta_entero():
    dias = {("pollo", c, date(2026, 12, d)): Decimal(21) for c in CIUDADES for d in (1, 2)}
    dias |= {("pollo", c, date(2026, 12, 2)): Decimal(2) for c in CIUDADES[:3]}
    apartados = revisar_dias(dias, _meses())
    assert set(apartados.values()) == {DIA_MEZCLADO}
    assert {k[2].day for k in apartados} == {2} and len(apartados) == 5, "tambien los que parecian bien"


def test_los_dias_corridos_de_diciembre_de_2026(settings):
    """Caso real: del 7 al 10 la fuente publico la quinua a Bs 33 el quintal."""
    datos = mercado.leer((settings.BASE_DIR / "datos" / "crudos" / "siip.csv").read_bytes())
    meses = {(p, c, f): v for (p, c, per, f), v in datos.items() if per == "mes"}
    dias = {(p, c, f): v for (p, c, per, f), v in datos.items() if per == "dia" and f <= date(2026, 12, 18)}
    malos = revisar_meses(meses)
    apartados = revisar_dias(dias, {k: v for k, v in meses.items() if k not in malos})
    assert len(malos) < len(meses) * 0.01, "la regla no borra datos a montones"
    assert {f.day for _, _, f in apartados if f.month == 12} == {7, 8, 9, 10}
    quedan = [v for k, v in dias.items() if k[0] == "quinua" and k not in apartados]
    assert min(quedan) > 500


# ---- API y pagina ----

def test_api_mayorista(client, con_mayorista):
    r = client.get("/api/v1/mercado/?tipo=mayorista&producto=pollo&ciudad=la-paz&periodo=dia").json()
    assert [p["fecha"] for p in r["results"]] == ["2026-12-03", "2026-12-02", "2026-12-01"]
    assert (r["results"][0]["precio"], r["results"][0]["venta"]) == ("23.00", "kilo")
    assert client.get("/api/v1/mercado/?desde=ayer").status_code == 400


def test_api_mayorista_esconde_lo_apartado_salvo_que_se_pida(client, con_mayorista):
    entra_siip([("pollo", "la-paz", "dia", "2026-12-04", "2")])
    assert client.get("/api/v1/mercado/?desde=2026-12-04").json()["count"] == 0
    malo = client.get("/api/v1/mercado/?apartados=true").json()["results"][0]
    assert (malo["precio"], malo["precio_venta"], malo["motivo"]) == (None, "2.00", "lejos_de_su_historia")


def test_instantanea_mayorista(client, con_mayorista):
    m = client.get("/api/v1/instantanea/").json()["mayorista"]
    assert m["ultimo_dia"] == "2026-12-03" and m["leidos"] == 70
    assert m["productos"][0] | {"equivalente": "pollo", "contenido": 1.0} == m["productos"][0]
    serie = m["series"][0]
    assert serie["dias"] == [["2026-12-01", 22.0], ["2026-12-02", 22.0], ["2026-12-03", 23.0]]
    assert len(serie["meses"]) == 11, "con tres dias no alcanza para un promedio de diciembre"


def test_el_promedio_se_calcula_aqui_cuando_hay_dias_buenos_de_sobra(client, con_mayorista):
    mas = [("pollo", c, "dia", f"2026-12-{d:02}", "24") for c in CIUDADES for d in range(4, 9)]
    entra_siip(mas + [("pollo", c, "mes", "2026-12-01", "30") for c in CIUDADES])
    serie = client.get("/api/v1/instantanea/").json()["mayorista"]["series"][0]
    assert serie["meses"][-1] == 23.375, "promedio de los 8 dias, no el 30 de la fuente"


def test_un_mes_con_dias_malos_queda_sin_el_promedio_de_la_fuente(client, con_mayorista):
    """Ese promedio ya trae sumado el dia malo. No se publica en la pagina ni en la API."""
    promedio = [("pollo", c, "mes", "2026-12-01", "21") for c in CIUDADES]
    entra_siip(promedio)
    assert client.get("/api/v1/instantanea/").json()["mayorista"]["series"][0]["meses"][-1] == 21
    entra_siip(promedio + [("pollo", "la-paz", "dia", "2026-12-04", "2")])
    paz, otra = client.get("/api/v1/instantanea/").json()["mayorista"]["series"][:2]
    assert paz["ciudad"] == "la-paz" and len(paz["meses"]) == 11 and paz["apartados"] == 2
    assert len(otra["meses"]) == 12, "en las demas ciudades no hubo dias malos"
    diciembre = "/api/v1/mercado/?periodo=mes&desde=2026-12-01"
    assert "la-paz" not in {p["ciudad"] for p in client.get(diciembre).json()["results"]}
    motivos = {p["ciudad"]: p["motivo"] for p in client.get(diciembre + "&apartados=true").json()["results"]}
    assert motivos == {"la-paz": "promedio_con_dias_malos"}


def test_la_pagina_recibe_solo_los_ultimos_31_dias(client, con_mayorista):
    entra_siip([("pollo", c, "dia", f, "23") for c in CIUDADES for f in ("2026-12-31", "2027-01-01", "2027-01-02")])
    dias = [d for d, _ in client.get("/api/v1/instantanea/").json()["mayorista"]["series"][0]["dias"]]
    assert dias == ["2026-12-03", "2026-12-31", "2027-01-01", "2027-01-02"], "quedan fuera el 1 y el 2 de diciembre"


def test_sin_mayorista_la_pagina_igual_funciona(client, con_precios):
    datos = client.get("/api/v1/instantanea/").json()
    assert datos["mayorista"] is None and datos["minorista_diario"] is None and datos["indicadores"] == {"ipc": None}
