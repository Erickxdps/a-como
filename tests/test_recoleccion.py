from decimal import Decimal

import httpx
import pytest
from django.db import IntegrityError, transaction

from precios.models import CambioDeFuente, Precio, PrecioPublicado, Recoleccion, Serie
from recoleccion import constancia, pma
from recoleccion.constancia import recolectar
from recoleccion.descarga import AGENTE, NoSePudoBajar, bajar

from .conftest import archivo, entra_pma, fila, meses

pytestmark = pytest.mark.django_db


def test_guarda_el_precio_y_la_constancia(con_precios):
    assert (con_precios.leidos, con_precios.nuevos, con_precios.cambiados) == (47, 47, 0)
    assert Precio.objects.count() == 47
    assert len(con_precios.huella) == 64 and con_precios.fin


def test_el_mismo_archivo_no_se_guarda_dos_veces(db):
    filas = [fila(m) for m in meses(2024)]
    entra_pma(*filas)
    segunda = entra_pma(*filas)
    assert segunda.estado == "sin_cambios"
    assert Precio.objects.count() == 12


def test_si_la_fuente_corrige_un_dato_queda_registrado(db):
    filas = [fila(m) for m in meses(2024)]
    primera = entra_pma(*filas)
    filas[3] = fila("2024-04", precio="14.90")
    segunda = entra_pma(*filas)
    cambio = CambioDeFuente.objects.get()
    assert (cambio.antes, cambio.despues) == (Decimal("14.5"), Decimal("14.9"))
    assert (segunda.nuevos, segunda.cambiados) == (0, 1)
    assert cambio.precio.precio_fuente == Decimal("14.9")
    assert cambio.precio.recoleccion_id == primera.id, "se conserva quien trajo el dato por primera vez"


@pytest.mark.parametrize(
    "filas, motivo",
    [
        ([fila("2024-01", moneda="USD")], "moneda"),
        ([fila("2024-01", precio="-3")], "precio"),
        ([fila("2024-01", precio="NaN")], "precio"),
        ([fila("2024-01", precio="abc")], "precio"),
        ([fila("2024-01"), fila("2024-01")], "repite"),
        ([fila("2024-01", ciudad="Atlantis")], "Atlantis"),
        ([], "no trae precios"),
    ],
)
def test_un_archivo_raro_se_rechaza_entero(con_precios, filas, motivo):
    rec = entra_pma(*filas)
    assert rec.estado == "fallo"
    assert motivo in rec.mensaje
    assert Precio.objects.count() == 47, "lo guardado antes no se toca"


def _con_precios(cuantas):
    """Las primeras `cuantas` filas de las 47 que mete la prueba `con_precios`, con los mismos numeros."""
    paz = [fila(m, precio=f"{14 + i * 0.1:.2f}") for i, m in enumerate(meses(2024, 24))]
    oruro = [fila(m, "Oruro City", precio=f"{15 + i * 0.1:.2f}") for i, m in enumerate(meses(2024, 24)) if m != "2025-03"]
    return (paz + oruro)[:cuantas]


def test_un_archivo_cortado_se_rechaza(con_precios):
    rec = entra_pma(*_con_precios(42))
    assert rec.estado == "fallo" and "Trae 42 datos y ya hay 47" in rec.mensaje


def test_lo_que_la_fuente_deja_de_mostrar_no_se_pierde(con_precios):
    rec = entra_pma(*_con_precios(43))
    assert (rec.estado, rec.leidos, rec.nuevos, rec.cambiados) == ("bien", 43, 0, 0)
    assert Precio.objects.count() == 47 and len(pma.leer(pma.copia(b""))) == 47


def test_lo_que_ya_no_viene_se_vuelve_a_revisar_con_lo_nuevo(db):
    """Un precio suelto recien se nota cuando los meses siguientes vuelven a lo de antes."""
    filas = [fila(m, precio="16" if m == "2025-01" else "10") for m in meses(2024, 16)]
    entra_pma(*filas[:13])
    assert Precio.objects.get(mes="2025-01-01").estado == "ok"
    entra_pma(*filas[:12], *filas[13:])  # ya sin enero
    assert Precio.objects.get(mes="2025-01-01").motivo == "salto_sin_explicacion"


def test_si_falla_a_mitad_de_camino_no_queda_nada_a_medias(con_precios):
    def guardar_y_fallar(rec, contenido, ultima):
        pma.guardar(rec, contenido, ultima)
        assert Precio.objects.count() == 48, "la fila nueva llego a entrar"
        raise RuntimeError("se corto la luz")

    rec = recolectar("pma", lambda: archivo(*_con_precios(47), fila("2026-01")), guardar_y_fallar)
    assert rec.estado == "fallo" and "se corto la luz" in rec.mensaje
    assert Precio.objects.count() == 47


def test_las_reglas_son_las_decisiones_y_tambien_el_codigo():
    assert {"catalogo.json", "decisiones.json", "fuente_original.csv", "revision.py", "diarios.py"} <= {
        r.name for r in constancia.REGLAS
    }


def test_si_cambian_las_reglas_se_revisa_todo_aunque_la_fuente_siga_igual(db, monkeypatch, tmp_path):
    reglas = tmp_path / "decisiones.json"
    reglas.write_text("una")
    monkeypatch.setattr(constancia, "REGLAS", [reglas])
    assert [entra_pma(fila("2024-01")).estado for _ in range(2)] == ["bien", "sin_cambios"]
    reglas.write_text("otra")
    assert entra_pma(fila("2024-01")).estado == "bien"


def test_un_mes_que_todavia_no_llego_se_rechaza(db):
    assert entra_pma(fila("2027-01")).estado == "bien"
    rec = entra_pma(fila("2027-01"), fila("2027-02"))
    assert rec.estado == "fallo" and "2027-02" in rec.mensaje


def test_un_producto_nuevo_se_guarda_pero_espera_al_catalogo(db):
    rec = entra_pma(fila("2024-01"), fila("2024-01", producto="Coca leaves"), fila("2024-01", producto="Rice (white)"))
    assert rec.estado == "bien" and rec.mensaje == "Productos que no estan en el catalogo: Coca leaves."
    assert (Precio.objects.count(), PrecioPublicado.objects.count()) == (3, 1)


def test_avisa_si_empieza_una_serie(con_precios):
    assert con_precios.mensaje == "", "la primera vez todas son nuevas"
    rec = entra_pma(*_con_precios(47), fila("2025-12", "Sucre", precio="16"))
    assert rec.mensaje == "Series nuevas, hay que comprobar su unidad: Meat (chicken, whole)|KG|Retail|Sucre."


def test_avisa_si_puede_que_la_fuente_haya_cambiado_una_unidad(con_precios):
    rec = entra_pma(*_con_precios(47), fila("2026-01", precio="7.5"))  # como si ahora viniera por libra
    assert rec.estado == "bien" and "cambiado la unidad de Meat (chicken, whole)|KG|Retail|La Paz City" in rec.mensaje
    nuevo = Precio.objects.get(mes="2026-01-01")
    assert (nuevo.estado, nuevo.motivo, nuevo.precio_base) == ("apartada", "cambio_de_nivel", None)


def test_faltan_columnas(db):
    rec = recolectar("pma", lambda: b"date,price\n2024-01-15,3\n", pma.guardar)
    assert rec.estado == "fallo" and "Faltan columnas" in rec.mensaje


def test_si_no_hay_internet_queda_anotado(con_precios):
    def sin_red():
        raise NoSePudoBajar("fallo la conexion")

    assert recolectar("pma", sin_red, pma.guardar).estado == "fallo"
    assert Recoleccion.objects.count() == 2


def test_lo_mayorista_se_guarda_pero_no_se_publica(db):
    entra_pma(*[fila(m, unidad="46 KG", precio="600", tipo="Wholesale") for m in meses(2024)])
    assert Serie.objects.get().producto is None
    assert not PrecioPublicado.objects.exists()


def test_guardar_de_nuevo_no_consulta_por_cada_precio(con_precios, django_assert_max_num_queries):
    filas = [fila(m, precio="20") for m in meses(2020, 72)]
    with django_assert_max_num_queries(20):  # la cantidad no depende de cuantos precios haya
        assert entra_pma(*filas).estado == "bien"


def test_la_base_no_acepta_un_apartado_con_precio(con_precios):
    p = Precio.objects.first()
    p.estado = "apartada"
    with pytest.raises(IntegrityError), transaction.atomic():
        p.save()


# ---- la vista SQL ----

def test_hace_un_anio_se_busca_por_fecha(con_precios):
    marzo = PrecioPublicado.objects.get(ciudad__slug="la-paz", mes="2025-03-01")
    assert marzo.hace_un_anio == Decimal("14.2")
    abril = PrecioPublicado.objects.get(ciudad__slug="oruro", mes="2025-04-01")
    assert abril.hace_un_anio == Decimal("15.3"), "el hueco de marzo no corre la comparacion"
    assert PrecioPublicado.objects.get(ciudad__slug="la-paz", mes="2024-01-01").hace_un_anio is None


def test_un_solo_precio_aunque_la_fuente_repita_el_producto(db):
    filas = [fila(m, "Santa Cruz City", "Sugar", "KG", "5.10") for m in meses(2024)]
    filas += [fila(m, "Santa Cruz City", "Sugar", "Libra", "2.35") for m in meses(2024)]
    entra_pma(*filas)
    assert Precio.objects.count() == 24
    assert PrecioPublicado.objects.count() == 12


def test_entre_dos_precios_se_queda_el_que_vino_bien_etiquetado(db):
    """La papa de Santa Cruz esta dos veces: por 3 libras con la etiqueta «KG», y por libra bien puesta."""
    papa = ("Santa Cruz City", "Potatoes (Irish, imilla)")
    entra_pma(fila("2018-01", *papa, "KG", "6.35"), fila("2018-01", *papa, "Libra", "2.00"))
    assert dict(Precio.objects.values_list("serie__unidad_fuente", "estado")) == {"KG": "convertida", "Libra": "ok"}
    assert PrecioPublicado.objects.get().precio == Decimal("4.35")


def test_se_publica_con_el_nombre_del_producto_que_es(db):
    entra_pma(fila("2018-01", producto="Maize (yellow)", unidad="Pound", precio="3.69"))
    assert Serie.objects.get().producto is None
    mote = PrecioPublicado.objects.get()
    assert (mote.producto.slug, mote.precio, mote.estado) == ("mote", Decimal("8.02"), "ok")


# ---- bajar archivos ----

def _cliente(respuestas):
    vistos = []

    def responder(pedido):
        vistos.append(pedido)
        r = respuestas[min(len(vistos), len(respuestas)) - 1]
        if isinstance(r, Exception):
            raise r
        return r

    return httpx.Client(transport=httpx.MockTransport(responder), headers={"User-Agent": AGENTE}), vistos


def test_reintenta_cuando_el_servidor_esta_ocupado():
    esperas = []
    ocupado = httpx.Response(429, headers={"retry-after": "7"})
    cliente, vistos = _cliente([ocupado, httpx.ConnectError("x"), httpx.Response(200, content=b"ok")])
    assert bajar("https://x.test/a", cliente=cliente, dormir=esperas.append) == b"ok"
    assert esperas == [7, 4]
    assert vistos[0].headers["user-agent"].startswith("a-como/")


@pytest.mark.parametrize("codigo", [401, 403, 404])
def test_no_insiste_si_le_niegan_el_acceso(codigo):
    cliente, vistos = _cliente([httpx.Response(codigo)])
    with pytest.raises(NoSePudoBajar, match=str(codigo)):
        bajar("https://x.test/a", cliente=cliente, dormir=lambda s: None)
    assert len(vistos) == 1


def test_corta_un_archivo_enorme(monkeypatch):
    monkeypatch.setattr("recoleccion.descarga.TOPE", 10)
    cliente, _ = _cliente([httpx.Response(200, content=b"x" * 11)])
    with pytest.raises(NoSePudoBajar, match="pasa de"):
        bajar("https://x.test/a", cliente=cliente)


def _hdx(sitio):
    ficha = f'{{"result": {{"resources": [{{"url": "https://{sitio}/a/wfp_food_prices_bol.csv"}}]}}}}'.encode()
    return lambda url: ficha if "package_show" in url else archivo(fila("2024-02"), fila("2024-01"))


def test_no_baja_datos_de_un_sitio_desconocido():
    with pytest.raises(NoSePudoBajar, match="otro sitio"):
        pma.traer(_hdx("otro.test"))


def test_de_lo_que_baja_se_queda_con_lo_que_usa():
    assert pma.traer(_hdx("data.humdata.org")).decode().splitlines() == [
        "date,market,commodity,unit,pricetype,currency,price",
        '2024-01-15,La Paz City,"Meat (chicken, whole)",KG,Retail,BOB,14.5',
        '2024-02-15,La Paz City,"Meat (chicken, whole)",KG,Retail,BOB,14.5',
    ]
