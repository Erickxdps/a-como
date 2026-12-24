from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from precios.models import Recoleccion
from recoleccion import pma, siip
from recoleccion.constancia import recolectar

FUENTES = {"pma": pma, "siip": siip}


class Command(BaseCommand):
    help = "Trae los precios de una fuente, los revisa y los guarda."

    def add_arguments(self, parser):
        parser.add_argument("fuente", choices=FUENTES)
        parser.add_argument("--archivo", type=Path, help="Usar un archivo ya bajado en vez de internet.")
        parser.add_argument("--forzar", action="store_true", help="Revisar de nuevo aunque no haya cambios.")
        parser.add_argument("--copia", type=Path, help="Solo siip: escribir aqui todo el historial como CSV.")

    def handle(self, *args, fuente, archivo, forzar, copia, **kwargs):
        modulo = FUENTES[fuente]
        rec = recolectar(fuente, archivo.read_bytes if archivo else modulo.traer, modulo.guardar, forzar=forzar)
        if rec.estado == Recoleccion.Estado.FALLO:
            raise CommandError(rec.mensaje)
        self.stdout.write(
            f"{fuente}, {rec.get_estado_display()}: {rec.leidos} leidos, {rec.nuevos} nuevos, "
            f"{rec.cambiados} cambiados. {rec.mensaje}"
        )
        if copia:
            if fuente != "siip":
                raise CommandError("--copia es solo para siip")
            filas = [(p, c, periodo, f.isoformat(), f"{v:.4f}") for (p, c, periodo, f), v in siip.guardado().items()]
            copia.write_bytes(siip.escribir(filas))
            self.stdout.write(f"Copia con {len(filas)} filas en {copia}")
