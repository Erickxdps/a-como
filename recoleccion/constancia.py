"""Toda recoleccion pasa por aqui: o entra completa o no cambia nada, y siempre queda anotada."""

import hashlib
import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from precios.models import Recoleccion

from .catalogo import fuente

log = logging.getLogger("acomo")
REGLAS = [settings.BASE_DIR / "datos" / n for n in ("catalogo.json", "decisiones.json", "fuente_original.csv")]
REGLAS += sorted((settings.BASE_DIR / "calidad").glob("*.py"))


class ArchivoRaro(Exception):
    """Los datos no tienen la forma esperada: mejor no tocar lo que ya esta guardado."""


def huella(contenido):
    """Cambia si cambia lo que trajo la fuente, una decision o una regla: en los tres casos hay que revisar todo."""
    suma = hashlib.sha256(contenido)
    for archivo in REGLAS:
        suma.update(archivo.read_bytes())
    return suma.hexdigest()


def recolectar(slug, traer, guardar, forzar=False):
    """`traer()` devuelve los bytes de la fuente y `guardar(rec, bytes, ultima)` los mete en la base."""
    f = fuente(slug)
    rec = Recoleccion.objects.create(fuente=f)
    try:
        contenido = traer()
        rec.huella = huella(contenido)
        ultima = f.recolecciones.filter(estado=Recoleccion.Estado.BIEN).first()
        if ultima and ultima.huella == rec.huella and not forzar:
            rec.estado, rec.mensaje = Recoleccion.Estado.SIN_CAMBIOS, "La fuente no publico nada nuevo."
        else:
            with transaction.atomic():
                guardar(rec, contenido, ultima)
            rec.estado = Recoleccion.Estado.BIEN
    except Exception as e:
        rec.estado, rec.mensaje = Recoleccion.Estado.FALLO, f"{type(e).__name__}: {e}"[:500]
        log.exception("Fallo la recoleccion de %s", slug)
    rec.fin = timezone.now()
    rec.save()
    return rec
