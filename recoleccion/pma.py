"""Precios minoristas mensuales: base del Programa Mundial de Alimentos en HDX (licencia CC BY-IGO)."""

import csv
import io
import json
from datetime import date
from decimal import Decimal, InvalidOperation

from django.utils import timezone

from calidad import POR_REVISAR, Dato, revisar
from precios.models import CambioDeFuente, Precio, Producto, Serie

from .catalogo import CATALOGO, ciudades, nombres_de_ciudades
from .constancia import ArchivoRaro
from .descarga import NoSePudoBajar, bajar

API = (
    "https://data.humdata.org/api/3/action/package_show"
    "?id=wfp-food-prices-for-bolivia-plurinational-state-of"
)
COLUMNAS = ["date", "market", "commodity", "unit", "pricetype", "currency", "price"]  # las que se usan
PARTE_MINIMA = 0.9  # con menos que esto de lo ya guardado, el archivo llego cortado


def traer(bajar=bajar):
    """Pregunta a HDX cual es el archivo vigente (la direccion cambia), lo baja y se queda con lo que usa."""
    recursos = json.loads(bajar(API))["result"]["resources"]
    for r in recursos:
        if r["url"].endswith("/wfp_food_prices_bol.csv"):
            if not r["url"].startswith("https://data.humdata.org/"):
                raise NoSePudoBajar("HDX devolvio una direccion de otro sitio")
            return escribir(leer(bajar(r["url"])))
    raise NoSePudoBajar("HDX ya no publica wfp_food_prices_bol.csv")


def escribir(datos):
    salida = io.StringIO()
    hoja = csv.writer(salida, lineterminator="\n")
    hoja.writerow(COLUMNAS)
    for d in sorted(datos, key=lambda d: (d.serie, d.mes)):
        hoja.writerow([f"{d.mes}-15", d.ciudad, d.producto, d.unidad, d.tipo, "BOB", f"{d.precio.normalize():f}"])
    return salida.getvalue().encode()


def leer(contenido):
    """Pasa el CSV a una lista de Dato. Si una fila viene mal se rechaza el archivo entero."""
    filas = csv.DictReader(io.StringIO(contenido.decode("utf-8-sig")))
    if faltan := set(COLUMNAS) - set(filas.fieldnames or []):
        raise ArchivoRaro(f"Faltan columnas: {', '.join(sorted(faltan))}")
    datos, vistos = [], set()
    for n, f in enumerate(filas, start=2):
        if f["date"].startswith("#"):  # segunda fila de etiquetas que a veces agrega HDX
            continue
        if f["currency"] != "BOB":
            raise ArchivoRaro(f"Fila {n}: moneda {f['currency']!r}")
        try:
            precio = Decimal(f["price"])
        except InvalidOperation:
            raise ArchivoRaro(f"Fila {n}: precio {f['price']!r}") from None
        if not precio.is_finite() or precio <= 0:
            raise ArchivoRaro(f"Fila {n}: precio {f['price']!r}")
        serie = "|".join([f["commodity"], f["unit"], f["pricetype"], f["market"]])
        mes = f["date"][:7]
        if (serie, mes) in vistos:
            raise ArchivoRaro(f"Fila {n}: {serie} repite el mes {mes}")
        vistos.add((serie, mes))
        datos.append(Dato(serie, f["commodity"], f["market"], f["unit"], f["pricetype"], mes, precio))
    if not datos:
        raise ArchivoRaro("El archivo no trae precios")
    return datos


def primer_dia(mes):
    anio, m = map(int, mes.split("-"))
    return date(anio, m, 1)


def _productos():
    """Guarda los productos y devuelve {nombre corto: Producto} y {nombre en la fuente: Producto}."""
    lista = CATALOGO["pma"]["productos"]
    guardados = Producto.objects.bulk_create(
        [
            Producto(slug=p["slug"], nombre=p["nombre"], categoria=p["categoria"], unidad=p["unidad"],
                     nota=p.get("nota", ""), orden=i)
            for i, p in enumerate(lista)
        ],
        update_conflicts=True, unique_fields=["slug"],
        update_fields=["nombre", "categoria", "unidad", "nota", "orden"],
    )
    return (
        {g.slug: g for g in guardados},
        {nombre: g for p, g in zip(lista, guardados, strict=True) for nombre in p["fuente"]},
    )


def guardado(precios=None):
    """Lo que ya hay en la base, como lo dijo la fuente."""
    datos = []
    for p in precios if precios is not None else Precio.objects.select_related("serie"):
        producto, unidad, tipo, ciudad = p.serie.clave.split("|")
        datos.append(Dato(p.serie.clave, producto, ciudad, unidad, tipo, f"{p.mes:%Y-%m}", p.precio_fuente))
    return datos


def guardar(rec, contenido, ultima):
    llegaron, nombres = leer(contenido), nombres_de_ciudades("pma")
    if nuevas := {d.ciudad for d in llegaron} - set(nombres):
        raise ArchivoRaro(f"Ciudades que no estan en el catalogo: {', '.join(sorted(nuevas))}")
    if (ultimo := max(d.mes for d in llegaron)) > f"{timezone.localdate():%Y-%m}":
        raise ArchivoRaro(f"Trae un mes que todavia no llego: {ultimo}")
    antes = {(p.serie.clave, p.mes): p for p in Precio.objects.select_related("serie")}
    if len(llegaron) < len(antes) * PARTE_MINIMA:
        raise ArchivoRaro(f"Trae {len(llegaron)} datos y ya hay {len(antes)} guardados")

    lugares, (por_slug, por_nombre) = ciudades(), _productos()
    conocidos = por_nombre.keys() | set(CATALOGO["pma"]["sin_publicar"])
    avisos = []
    if raros := {d.producto for d in llegaron if d.tipo == "Retail"} - conocidos:
        avisos.append(f"Productos que no estan en el catalogo: {', '.join(sorted(raros))}.")
    if antes and (nuevas := {d.serie for d in llegaron if d.tipo == "Retail"} - {serie for serie, _ in antes}):
        avisos.append(f"Series nuevas, hay que comprobar su unidad: {', '.join(sorted(nuevas))}.")
    Serie.objects.bulk_create(
        [
            Serie(
                fuente=rec.fuente, clave=clave, nombre_fuente=d.producto, unidad_fuente=d.unidad,
                minorista=d.tipo == "Retail", ciudad=lugares[nombres[d.ciudad]],
                producto=por_nombre.get(d.producto) if d.tipo == "Retail" else None,
            )
            for clave, d in sorted({d.serie: d for d in llegaron}.items())
        ],
        update_conflicts=True, unique_fields=["fuente", "clave"],
        update_fields=["nombre_fuente", "unidad_fuente", "minorista", "ciudad", "producto"],
    )
    series = {s.clave: s for s in rec.fuente.series.all()}

    # Lo que la fuente dejo de mostrar se conserva y se revisa junto con lo nuevo.
    traidos = {(d.serie, d.mes) for d in llegaron}
    datos = llegaron + [d for d in guardado(antes.values()) if (d.serie, d.mes) not in traidos]
    filas, cambios, dudosas = [], {}, set()
    for d, v in zip(sorted(datos, key=lambda d: (d.serie, d.mes)), revisar(datos), strict=True):
        serie, mes = series[d.serie], primer_dia(d.mes)
        viejo = antes.get((d.serie, mes))
        if viejo is None:
            rec.nuevos += 1
        elif viejo.precio_fuente != d.precio:
            cambios[viejo.id] = (viejo.precio_fuente, d.precio)
        if v.motivo in POR_REVISAR:
            dudosas.add(d.serie)
        filas.append(
            Precio(
                serie=serie, mes=mes, precio_fuente=d.precio, precio_base=v.precio_base, estado=v.estado,
                unidad_real=v.unidad_real, producto_real=por_slug.get(v.producto_real), motivo=v.motivo,
                detalle=v.detalle[:400], gemela=series.get(v.gemela),
                recoleccion_id=viejo.recoleccion_id if viejo else rec.id,  # _id: sin ir a la base por cada fila
            )
        )
    Precio.objects.bulk_create(
        filas, batch_size=2000, update_conflicts=True, unique_fields=["serie", "mes"],
        update_fields=["precio_fuente", "precio_base", "estado", "unidad_real", "producto_real", "motivo", "detalle",
                       "gemela"],
    )
    CambioDeFuente.objects.bulk_create(
        CambioDeFuente(precio_id=i, recoleccion=rec, antes=a, despues=b) for i, (a, b) in cambios.items()
    )
    if dudosas:
        avisos.append(f"Puede que la fuente haya cambiado la unidad de {', '.join(sorted(dudosas))}: "
                      "mirar datos/decisiones.json.")
    rec.leidos, rec.cambiados, rec.mensaje = len(llegaron), len(cambios), " ".join(avisos)[:500]


def copia(contenido):
    return escribir(guardado())
