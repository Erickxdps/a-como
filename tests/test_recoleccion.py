from decimal import Decimal

import httpx
import pytest
from django.db import IntegrityError, transaction

from precios.models import CambioDeFuente, Precio, PrecioPublicado, Recoleccion, Serie
from recoleccion import pma
from recoleccion.constancia import recolectar
from recoleccion.descarga import AGENTE, NoSePudoBajar, bajar

from .conftest import entra_pma, fila, meses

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


def test_un_archivo_a_medias_no_reemplaza_a_uno_completo(con_precios):
    rec = entra_pma(*[fila(m) for m in meses(2024)])
    assert rec.estado == "fallo" and "la vez anterior trajo 47" in rec.mensaje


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


def test_no_baja_datos_de_un_sitio_desconocido(monkeypatch):
    respuesta = b'{"result": {"resources": [{"url": "https://otro.test/wfp_food_prices_bol.csv"}]}}'
    monkeypatch.setattr(pma, "bajar", lambda url: respuesta)
    with pytest.raises(NoSePudoBajar, match="otro sitio"):
        pma.traer()
