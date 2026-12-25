from datetime import date
from decimal import Decimal

import pytest

from precios.models import ValorIndicador
from recoleccion import bcb
from recoleccion.constancia import ArchivoRaro, recolectar

pytestmark = pytest.mark.django_db


def tabla(*filas):
    return "<table>" + "".join(
        f"<tr><td><span>\n 30 de {mes} {anio} </span></td><td>{ipc}</td><td>{m} %</td><td>{a} %</td><td>0,00 %</td></tr>"
        for mes, anio, ipc, m, a in filas
    ) + "</table>"


def entra(texto):
    return recolectar("bcb", texto.encode, bcb.guardar)


@pytest.fixture
def historial():
    rec = entra("mes,ipc,variacion_anual\n" + "".join(f"2025-{m:02},100,\n" for m in range(1, 13)))
    assert (rec.estado, rec.nuevos) == ("bien", 12)


def test_lee_la_tabla_del_banco():
    html = tabla(("Noviembre", 2026, "157,72", "1,10", "7,83"), ("Julio", 2026, "149,92", "-2,79", "4,93"))
    assert bcb.leer_tabla(html) == [("2026-11", "157.72", "7.83"), ("2026-07", "149.92", "4.93")]
    with pytest.raises(ArchivoRaro):
        bcb.leer_tabla("<html>En mantenimiento</html>")


def test_guarda_los_meses_que_cuadran_y_nombra_los_que_no(historial):
    rec = entra("mes,ipc,variacion_anual\n2026-01,105,5.00\n2026-02,105,8.00\n")
    assert (rec.estado, rec.nuevos) == ("bien", 1) and "2026-02" in rec.mensaje
    assert ValorIndicador.objects.get(fecha=date(2026, 1, 1)).valor == Decimal(105)
    assert not ValorIndicador.objects.filter(fecha=date(2026, 2, 1)).exists()


@pytest.mark.parametrize(("anual", "entra_"), [("5.20", True), ("4.80", True), ("5.21", False), ("4.79", False)])
def test_se_acepta_solo_la_diferencia_del_redondeo(historial, anual, entra_):
    entra(f"mes,ipc,variacion_anual\n2026-01,105,{anual}\n2026-02,101,1.00\n")
    assert ValorIndicador.objects.filter(fecha=date(2026, 1, 1)).exists() is entra_


def test_si_el_banco_corrige_un_mes_queda_contado(historial):
    entra("mes,ipc,variacion_anual\n2026-01,105,5.00\n")
    rec = entra("mes,ipc,variacion_anual\n2026-01,106,6.00\n2026-02,107,7.00\n")
    assert (rec.nuevos, rec.cambiados) == (1, 1)
    assert ValorIndicador.objects.get(fecha=date(2026, 1, 1)).valor == Decimal(106)


def test_si_cambia_la_base_del_indice_no_se_inventa_una_caida(historial):
    """En 2018 el indice paso de 171 a 101 sin que los precios bajaran."""
    rec = entra("mes,ipc,variacion_anual\n2026-01,59,5.00\n")
    assert rec.estado == "fallo" and "base del indice" in rec.mensaje
    assert ValorIndicador.objects.count() == 12


def test_traer_pide_solo_los_dos_ultimos_anios():
    pedidas = []

    def bajar(url):
        pedidas.append(url)
        return tabla(("Noviembre", 2026, "157,72", "1,10", "7,83")).encode()

    assert bcb.traer(bajar) == b"mes,ipc,variacion_anual\n2026-11,157.72,7.83\n"
    assert len(pedidas) == 1 and "saa=2008" not in pedidas[0]


def test_el_historial_guardado_coincide_con_la_inflacion_publicada(settings):
    """Contra la variacion a 12 meses que publica el Banco Central en noviembre y junio de 2026."""
    filas = (settings.BASE_DIR / "datos" / "crudos" / "bcb.csv").read_text().split()[1:]
    ipc = {f.split(",")[0]: float(f.split(",")[1]) for f in filas}
    assert round((ipc["2026-11"] / ipc["2025-11"] - 1) * 100, 1) == 7.8
    assert round((ipc["2026-06"] / ipc["2025-06"] - 1) * 100, 1) == 9.2
    assert round((ipc["2018-01"] / ipc["2017-01"] - 1) * 100, 1) == 2.9, "el empalme de 2018"
