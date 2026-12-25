"""Lo comun a las dos fuentes que publican por dia: el SIIP (al por mayor) y el OAP (al por menor).

Lo que traen se pasa a un CSV simple, que es lo que se guarda y se versiona. Hace falta porque ninguna
muestra su historial: el SIIP deja ver los dias del ultimo mes y el OAP solo los ultimos seis.
"""

import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

from django.utils import timezone

from precios.models import PrecioDeMercado, Producto, ProductoDeMercado

from .catalogo import CATALOGO, ciudades
from .constancia import ArchivoRaro

COLUMNAS = ["producto", "ciudad", "periodo", "fecha", "precio"]


def escribir(filas):
    """`filas` son (producto, ciudad, periodo, fecha, precio)."""
    salida = io.StringIO()
    hoja = csv.writer(salida, lineterminator="\n")
    hoja.writerow(COLUMNAS)
    hoja.writerows(sorted((p, c, periodo, str(fecha), f"{Decimal(precio):.4f}") for p, c, periodo, fecha, precio in filas))
    return salida.getvalue().encode()


def leer(contenido):
    """Pasa el CSV a {(producto, ciudad, periodo, fecha): precio}."""
    hoja = csv.DictReader(io.StringIO(contenido.decode("utf-8")))
    if hoja.fieldnames != COLUMNAS:
        raise ArchivoRaro(f"Las columnas deben ser {', '.join(COLUMNAS)}")
    datos = {}
    for n, f in enumerate(hoja, start=2):
        try:
            clave = (f["producto"], f["ciudad"], f["periodo"], date.fromisoformat(f["fecha"]))
            precio = Decimal(f["precio"])
        except (InvalidOperation, TypeError, ValueError):
            raise ArchivoRaro(f"Fila {n}: {f}") from None
        if clave in datos or f["periodo"] not in ("mes", "dia") or not precio.is_finite() or precio <= 0:
            raise ArchivoRaro(f"Fila {n}: {f}")
        datos[clave] = precio
    if not datos:
        raise ArchivoRaro("El archivo no trae precios")
    return datos


def guardado(slug):
    """Todo lo que ya hay de esa fuente, tal como lo publico ella."""
    filas = PrecioDeMercado.objects.filter(producto__tipo=CATALOGO[slug]["tipo"]).values_list(
        "producto__slug", "ciudad__slug", "periodo", "fecha", "precio_venta"
    )
    return {(p, c, periodo, fecha): precio for p, c, periodo, fecha, precio in filas.iterator()}


def copia(slug):
    """El CSV con todo el historial, no solo con lo que la fuente muestra hoy."""
    return escribir((*clave, precio) for clave, precio in guardado(slug).items())


def _productos(slug):
    equivalentes = {p.slug: p for p in Producto.objects.all()}
    guardados = ProductoDeMercado.objects.bulk_create(
        [
            ProductoDeMercado(
                tipo=CATALOGO[slug]["tipo"], slug=p["slug"], nombre=p["nombre"], categoria=p["categoria"],
                unidad=p["unidad"], venta=p["venta"], contenido=Decimal(p["contenido"]),
                equivalente=equivalentes.get(p["equivalente"]), orden=i,
            )
            for i, p in enumerate(CATALOGO[slug]["productos"])
        ],
        update_conflicts=True, unique_fields=["tipo", "slug"],
        update_fields=["nombre", "categoria", "unidad", "venta", "contenido", "equivalente", "orden"],
    )
    return {p.slug: p for p in guardados}


def guardar(rec, contenido, revisar):
    """Suma lo nuevo a lo que ya habia y revisa todo junto: un dato nuevo puede cambiar el veredicto de otro.

    `revisar(meses, dias)` recibe dos {(producto, ciudad, fecha): precio} y devuelve los apartados de cada uno.
    """
    llegaron, productos, lugares = leer(contenido), _productos(rec.fuente.slug), ciudades()
    if raros := sorted(c[:2] for c in llegaron if c[0] not in productos or c[1] not in lugares):
        raise ArchivoRaro(f"Producto o ciudad que no esta en el catalogo: {raros[0]}")
    if (ultima := max(c[3] for c in llegaron)) > timezone.localdate():
        raise ArchivoRaro(f"Trae una fecha que todavia no llego: {ultima}")
    if faltan := productos.keys() - {c[0] for c in llegaron}:
        rec.mensaje = f"Esta vez no llego: {', '.join(sorted(faltan))}."
    antes = guardado(rec.fuente.slug)
    rec.leidos = len(llegaron)
    rec.nuevos = len(llegaron.keys() - antes.keys())
    rec.cambiados = sum(1 for k, v in llegaron.items() if k in antes and antes[k] != v)

    todo = {"mes": {}, "dia": {}}
    for (p, c, periodo, fecha), precio in (antes | llegaron).items():
        todo[periodo][(p, c, fecha)] = precio
    motivos = dict(zip(("mes", "dia"), revisar(todo["mes"], todo["dia"]), strict=True))

    PrecioDeMercado.objects.bulk_create(
        [
            PrecioDeMercado(
                producto=productos[p], ciudad=lugares[c], periodo=periodo, fecha=fecha, precio_venta=precio,
                precio_base=None if (p, c, fecha) in motivos[periodo] else precio / productos[p].contenido,
                motivo=motivos[periodo].get((p, c, fecha), ""), recoleccion=rec,
            )
            for periodo, precios in todo.items() for (p, c, fecha), precio in precios.items()
        ],
        batch_size=2000, update_conflicts=True, unique_fields=["producto", "ciudad", "periodo", "fecha"],
        update_fields=["precio_venta", "precio_base", "motivo"],
    )
