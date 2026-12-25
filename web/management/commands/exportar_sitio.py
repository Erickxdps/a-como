"""Genera la pagina como archivos sueltos, para publicarla donde no corre Django."""

import re
import shutil
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.management.base import BaseCommand, CommandError
from django.template.loader import render_to_string

from api.views import texto_instantanea
from precios.models import PrecioPublicado
from web.seguridad import EN_LA_PAGINA


class Command(BaseCommand):
    help = "Escribe index.html, los estaticos y los datos en una carpeta."

    def add_arguments(self, parser):
        parser.add_argument("carpeta", type=Path)
        parser.add_argument("--url-api", default="", help="Direccion publica de la API, si existe.")

    def handle(self, *args, carpeta, url_api, **kwargs):
        if not PrecioPublicado.objects.exists():
            raise CommandError("No hay precios guardados. Corre primero: manage.py recolectar")
        if settings.STORAGES["staticfiles"]["BACKEND"].startswith("whitenoise"):
            raise CommandError("Quita ACOMO_ESTATICOS_CON_HUELLA para exportar.")
        if carpeta.exists() and any(carpeta.iterdir()) and not (carpeta / ".a-como").exists():
            raise CommandError(f"{carpeta} tiene otros archivos y no la hizo este comando: elige otra.")
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / ".a-como").write_text("Carpeta generada por exportar_sitio; se puede borrar.\n")

        html = render_to_string("web/inicio.html", {
            "url_instantanea": "datos/instantanea.json", "url_api": url_api, "url_codigo": settings.URL_CODIGO,
        })
        # /estaticos/web/x.css -> web/x.css, para que funcione en cualquier subcarpeta
        html = re.sub(rf'(["\']){re.escape(settings.STATIC_URL)}', r"\1", html)
        juego = '<meta charset="utf-8">'
        html = html.replace(juego, f'{juego}\n<meta http-equiv="Content-Security-Policy" content="{EN_LA_PAGINA}">', 1)

        shutil.rmtree(carpeta / "web", ignore_errors=True)
        shutil.copytree(finders.find("web"), carpeta / "web")
        (carpeta / "datos").mkdir(exist_ok=True)
        (carpeta / "datos" / "instantanea.json").write_text(texto_instantanea(), encoding="utf-8")
        (carpeta / "index.html").write_text(html, encoding="utf-8")
        (carpeta / ".nojekyll").touch()
        peso = sum(a.stat().st_size for a in carpeta.rglob("*") if a.is_file())
        self.stdout.write(f"Sitio listo en {carpeta} ({peso / 1024:.0f} KB)")
