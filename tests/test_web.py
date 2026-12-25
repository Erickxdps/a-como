import json
import re

import pytest
from django.core.management import CommandError, call_command

pytestmark = pytest.mark.django_db


def test_la_pagina_abre_con_politica_estricta(client, con_precios):
    r = client.get("/")
    assert r.status_code == 200
    politica = r["Content-Security-Policy"]
    assert "default-src 'none'" in politica and "unsafe" not in politica
    assert "frame-ancestors 'none'" in politica, "nadie puede meterla dentro de otra pagina"
    html = r.content.decode()
    assert 'data-instantanea="/api/v1/instantanea/"' in html
    assert not re.search(r"<style|\sstyle=|\son\w+=|<script(?![^>]*\bsrc=)", html), "nada escrito dentro del HTML"


def test_la_documentacion_de_la_api_no_carga_nada_de_afuera(client, db):
    html = client.get("/api/").content.decode()
    assert not re.search(r'(src|href)="https?://', html)


def test_salud(client, con_precios):
    r = client.get("/salud/").json()
    assert r["base"] is True and r["ultima_recoleccion"]["estado"] == "bien"


def test_exportar_sitio(tmp_path, con_precios):
    destino = tmp_path / "sitio"
    call_command("exportar_sitio", destino)
    html = (destino / "index.html").read_text()
    assert 'data-instantanea="datos/instantanea.json"' in html
    locales = [u for u in re.findall(r'(?:src|href)="([^"#]+)"', html) if not u.startswith("http")]
    assert locales and all(not u.startswith("/") and (destino / u).is_file() for u in locales), locales
    assert json.loads((destino / "datos" / "instantanea.json").read_text())["ultimo_mes"] == "2025-12"
    politica = re.search(r'<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="(.+)">', html)[1]
    assert "default-src 'none'" in politica and "unsafe" not in politica, "va antes de todo lo que se carga"
    assert "frame-ancestors" not in politica, "dentro de la pagina el navegador no la acepta"
    call_command("exportar_sitio", destino)  # repetir no falla


def test_exportar_no_pisa_una_carpeta_ajena(tmp_path, con_precios):
    (tmp_path / "importante.txt").write_text("no borrar")
    with pytest.raises(CommandError, match="otros archivos"):
        call_command("exportar_sitio", tmp_path)
    assert (tmp_path / "importante.txt").exists()


def test_exportar_sin_datos_avisa(tmp_path, db):
    with pytest.raises(CommandError, match="No hay precios"):
        call_command("exportar_sitio", tmp_path / "s")
