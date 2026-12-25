from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from precios.models import Recoleccion
from recoleccion import bcb, oap, pma, siip
from recoleccion.constancia import recolectar

# El orden importa: los productos de mercado apuntan a su equivalente del PMA.
FUENTES = {"pma": pma, "siip": siip, "oap": oap, "bcb": bcb}
CARPETA = settings.BASE_DIR / "datos" / "crudos"


class Command(BaseCommand):
    help = "Trae los precios de las fuentes, los revisa y los guarda. Si una falla, sigue con las demas."

    def add_arguments(self, parser):
        parser.add_argument("fuentes", nargs="*", metavar="fuente", help=f"{', '.join(FUENTES)}. Sin ninguna, todas.")
        parser.add_argument(
            "--guardado", action="store_true",
            help="Cargar datos/crudos, sin internet, en las fuentes que todavia no tienen nada (con --forzar, en todas).",
        )
        parser.add_argument("--copia", action="store_true", help="Dejar el historial completo en datos/crudos.")
        parser.add_argument("--forzar", action="store_true", help="Revisar de nuevo aunque no haya cambios.")

    def handle(self, *args, fuentes, guardado, copia, forzar, **kwargs):
        if raras := set(fuentes) - set(FUENTES):
            raise CommandError(f"No conozco {', '.join(sorted(raras))}. Las fuentes son: {', '.join(FUENTES)}")
        fallaron = []
        for slug in fuentes or FUENTES:
            modulo, archivo, traido = FUENTES[slug], CARPETA / f"{slug}.csv", []
            # Lo guardado puede ser mas viejo que la base: cargarlo de nuevo desharia correcciones.
            if guardado and not forzar and Recoleccion.objects.filter(fuente__slug=slug, estado="bien").exists():
                self.stdout.write(f"{slug}: ya tiene datos, no se toca.")
                continue

            def traer(modulo=modulo, archivo=archivo, traido=traido):
                traido.append(archivo.read_bytes() if guardado else modulo.traer())
                return traido[0]

            rec = recolectar(slug, traer, modulo.guardar, forzar=forzar)
            self.stdout.write(
                f"{slug}, {rec.get_estado_display()}: {rec.leidos} leidos, {rec.nuevos} nuevos, "
                f"{rec.cambiados} cambiados. {rec.mensaje}"
            )
            if rec.estado == Recoleccion.Estado.FALLO:
                fallaron.append(slug)
            elif copia:
                archivo.write_bytes(modulo.copia(traido[0]))
        if fallaron:
            raise CommandError(f"Fallaron: {', '.join(fallaron)}. Lo guardado antes sigue igual.")
