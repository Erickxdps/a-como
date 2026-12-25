from datetime import date
from pathlib import Path

import pytest
from django.core.cache import cache
from django.utils import timezone

from calidad import revisar
from calidad.informe import leer_csv
from recoleccion import mercado, oap, pma, siip
from recoleccion.constancia import recolectar

CABECERA = (
    "date,admin1,admin2,market,market_id,latitude,longitude,category,commodity,commodity_id,"
    "unit,priceflag,pricetype,currency,price,usdprice"
)
POLLO = "Meat (chicken, whole)"


def fila(mes, ciudad="La Paz City", producto=POLLO, unidad="KG", precio="14.50", tipo="Retail", moneda="BOB"):
    return f'{mes}-15,X,X,{ciudad},1,-16.5,-68.15,x,"{producto}",1,{unidad},actual,{tipo},{moneda},{precio},1'


def archivo(*filas):
    return "\n".join([CABECERA, *filas]).encode()


def entra_pma(*filas, **opciones):
    """Mete en la base un archivo del PMA hecho con estas filas."""
    return recolectar("pma", lambda: archivo(*filas), pma.guardar, **opciones)


def entra_siip(filas, **opciones):
    return recolectar("siip", lambda: mercado.escribir(filas), siip.guardar, **opciones)


def entra_oap(filas, **opciones):
    return recolectar("oap", lambda: mercado.escribir(filas), oap.guardar, **opciones)


def meses(anio, n=12):
    return [f"{anio + i // 12}-{i % 12 + 1:02}" for i in range(n)]


@pytest.fixture(scope="session")
def datos():
    """El archivo del PMA como estaba en octubre de 2026: el de datos/crudos cambia cada vez que se recolecta."""
    return leer_csv(Path(__file__).parent / "datos" / "pma-hasta-2026-10.csv.gz")


@pytest.fixture(scope="session")
def veredictos(datos):
    return revisar(datos)


@pytest.fixture(autouse=True)
def _siempre_el_mismo_dia(monkeypatch):
    """Una fecha futura se rechaza: sin esto, las pruebas cambiarian de resultado segun cuando se corran."""
    monkeypatch.setattr(timezone, "localdate", lambda *a: date(2027, 1, 15))


@pytest.fixture(autouse=True)
def _sin_cache():
    cache.clear()


@pytest.fixture
def con_precios(db):
    """Dos anios de pollo en dos ciudades; a Oruro le falta marzo de 2025."""
    filas = [fila(m, precio=f"{14 + i * 0.1:.2f}") for i, m in enumerate(meses(2024, 24))]
    filas += [fila(m, "Oruro City", precio=f"{15 + i * 0.1:.2f}") for i, m in enumerate(meses(2024, 24)) if m != "2025-03"]
    rec = entra_pma(*filas)
    assert rec.estado == "bien", rec.mensaje
    return rec


CIUDADES = ["la-paz", "el-alto", "cochabamba", "santa-cruz", "oruro"]


def historia_mayorista(precio="20", producto="pollo", anio=2026, n=11):
    return [(producto, c, "mes", f"{m}-01", precio) for m in meses(anio, n) for c in CIUDADES]


@pytest.fixture
def con_mayorista(con_precios):
    """Pollo a Bs 20 todo 2026 y tres dias de diciembre a Bs 22, 22 y 23."""
    dias = [("pollo", c, "dia", f"2026-12-{d:02}", p) for c in CIUDADES for d, p in [(1, "22"), (2, "22"), (3, "23")]]
    rec = entra_siip(historia_mayorista() + dias)
    assert rec.estado == "bien", rec.mensaje
    return rec
