"""La orden que trae todas las fuentes."""

import pytest
from django.core.management import CommandError, call_command

from precios.models import Fuente, Recoleccion
from recoleccion.descarga import NoSePudoBajar
from recoleccion.management.commands import recolectar as orden

from .conftest import CIUDADES, archivo, entra_siip, fila, historia_mayorista, meses

pytestmark = pytest.mark.django_db


@pytest.fixture
def fuentes(monkeypatch, tmp_path):
    """Las cuatro fuentes con datos chicos y sin internet; el OAP esta caido."""
    def caido():
        raise NoSePudoBajar("respondio 503")

    monkeypatch.setattr(orden, "CARPETA", tmp_path)
    monkeypatch.setattr(orden.pma, "traer", lambda: archivo(*[fila(m) for m in meses(2026, 10)]))
    monkeypatch.setattr(orden.siip, "traer", lambda: orden.siip.mercado.escribir(historia_mayorista()))
    monkeypatch.setattr(orden.oap, "traer", caido)
    monkeypatch.setattr(orden.bcb, "traer", lambda: b"mes,ipc,variacion_anual\n2026-10,156.01,\n")
    return tmp_path


def test_si_una_fuente_falla_las_demas_entran_y_se_avisa(fuentes, capsys):
    with pytest.raises(CommandError, match="Fallaron: oap"):
        call_command("recolectar", "--copia")
    assert dict(Recoleccion.objects.values_list("fuente__slug", "estado")) == {
        "pma": "bien", "siip": "bien", "oap": "fallo", "bcb": "bien",
    }
    assert sorted(a.name for a in fuentes.iterdir()) == ["bcb.csv", "pma.csv", "siip.csv"], "lo que fallo no se pisa"


def test_lo_copiado_vuelve_a_entrar_sin_cambios(fuentes):
    call_command("recolectar", "pma", "siip", "bcb", "--copia")
    assert len((fuentes / "siip.csv").read_text().splitlines()) == 1 + 11 * len(CIUDADES)
    call_command("recolectar", "pma", "siip", "bcb", "--guardado", "--forzar")
    ultimas = Recoleccion.objects.order_by("-id")[:3]
    assert [(r.estado, r.nuevos, r.cambiados) for r in ultimas] == [("bien", 0, 0)] * 3


def test_lo_guardado_no_pisa_una_base_que_ya_tiene_datos(fuentes, capsys):
    """El archivo del repositorio puede ser mas viejo que la base."""
    call_command("recolectar", "siip", "--copia")
    viejo = (fuentes / "siip.csv").read_bytes()
    entra_siip([("pollo", "la-paz", "mes", "2026-05-01", "21")])
    call_command("recolectar", "siip", "--guardado")
    assert "ya tiene datos" in capsys.readouterr().out
    assert orden.siip.mercado.copia("siip") != viejo, "la correccion de mayo sigue ahi"


def test_una_fuente_que_no_existe_no_deja_rastro(fuentes):
    with pytest.raises(CommandError, match="No conozco otra"):
        call_command("recolectar", "otra")
    assert not Fuente.objects.exists()
