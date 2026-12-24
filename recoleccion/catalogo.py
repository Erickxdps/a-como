"""Ciudades, productos y fuentes salen de datos/catalogo.json."""

import json

from django.conf import settings

from precios.models import Ciudad, Fuente

CATALOGO = json.loads((settings.BASE_DIR / "datos" / "catalogo.json").read_text(encoding="utf-8"))


def fuente(slug):
    f = CATALOGO[slug]["fuente"]
    return Fuente.objects.update_or_create(slug=slug, defaults={k: v for k, v in f.items() if k != "slug"})[0]


def ciudades():
    """Las guarda y devuelve {slug: Ciudad}."""
    lista = [
        Ciudad(slug=c["slug"], nombre=c["nombre"], departamento=c["departamento"],
               latitud=c["lat"], longitud=c["lon"], orden=i)
        for i, c in enumerate(CATALOGO["ciudades"])
    ]
    guardadas = Ciudad.objects.bulk_create(
        lista, update_conflicts=True, unique_fields=["slug"],
        update_fields=["nombre", "departamento", "latitud", "longitud", "orden"],
    )
    return {c.slug: c for c in guardadas}


def nombres_de_ciudades(fuente_slug):
    """{como la llama la fuente: slug nuestro}"""
    return {c[fuente_slug]: c["slug"] for c in CATALOGO["ciudades"] if c[fuente_slug]}
