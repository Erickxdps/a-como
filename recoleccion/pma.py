"""Precios minoristas mensuales: base del Programa Mundial de Alimentos en HDX (licencia CC BY-IGO)."""

import csv
import io
import json
from datetime import date
from decimal import Decimal, InvalidOperation

from calidad import Dato, revisar
from precios.models import CambioDeFuente, Precio, Producto, Serie

from .catalogo import CATALOGO, ciudades, nombres_de_ciudades
from .constancia import ArchivoRaro
from .descarga import NoSePudoBajar, bajar

API = (
    "https://data.humdata.org/api/3/action/package_show"
    "?id=wfp-food-prices-for-bolivia-plurinational-state-of"
)
COLUMNAS = {"date", "market", "commodity", "unit", "pricetype", "currency", "price"}


def traer():
    """Pregunta a HDX cual es el archivo vigente (la direccion cambia) y lo baja."""
    recursos = json.loads(bajar(API))["result"]["resources"]
    for r in recursos:
        if r["url"].endswith("/wfp_food_prices_bol.csv"):
            if not r["url"].startswith("https://data.humdata.org/"):
                raise NoSePudoBajar("HDX devolvio una direccion de otro sitio")
            return bajar(r["url"])
    raise NoSePudoBajar("HDX ya no publica wfp_food_prices_bol.csv")


def leer(contenido):
    """Pasa el CSV a una lista de Dato. Si una fila viene mal se rechaza el archivo entero."""
    filas = csv.DictReader(io.StringIO(contenido.decode("utf-8-sig")))
    if faltan := COLUMNAS - set(filas.fieldnames or []):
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
    """Guarda los productos y devuelve {nombre en la fuente: Producto}."""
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
    return {nombre: g for p, g in zip(lista, guardados, strict=True) for nombre in p["fuente"]}


def guardar(rec, contenido, ultima):
    datos, nombres = leer(contenido), nombres_de_ciudades("pma")
    if nuevas := {d.ciudad for d in datos} - set(nombres):
        raise ArchivoRaro(f"Ciudades que no estan en el catalogo: {', '.join(sorted(nuevas))}")
    if ultima and len(datos) < ultima.leidos * 0.9:
        raise ArchivoRaro(f"Trae {len(datos)} datos y la vez anterior trajo {ultima.leidos}")

    lugares, productos = ciudades(), _productos()
    Serie.objects.bulk_create(
        [
            Serie(
                fuente=rec.fuente, clave=clave, nombre_fuente=d.producto, unidad_fuente=d.unidad,
                minorista=d.tipo == "Retail", ciudad=lugares[nombres[d.ciudad]],
                producto=productos.get(d.producto) if d.tipo == "Retail" else None,
            )
            for clave, d in sorted({d.serie: d for d in datos}.items())
        ],
        update_conflicts=True, unique_fields=["fuente", "clave"],
        update_fields=["nombre_fuente", "unidad_fuente", "minorista", "ciudad", "producto"],
    )
    series = {s.clave: s for s in rec.fuente.series.all()}
    antes = {(p.serie_id, p.mes): p for p in Precio.objects.filter(serie__fuente=rec.fuente)}
    veredictos = {(v.serie, v.mes): v for v in revisar(datos)}

    filas, cambios = [], {}
    for d in datos:
        v, serie, mes = veredictos[(d.serie, d.mes)], series[d.serie], primer_dia(d.mes)
        viejo = antes.get((serie.id, mes))
        if viejo is None:
            rec.nuevos += 1
        elif viejo.precio_fuente != d.precio:
            cambios[viejo.id] = (viejo.precio_fuente, d.precio)
        filas.append(
            Precio(
                serie=serie, mes=mes, precio_fuente=d.precio, precio_base=v.precio_base, estado=v.estado,
                unidad_real=v.unidad_real, motivo=v.motivo, detalle=v.detalle[:400], gemela=series.get(v.gemela),
                recoleccion_id=viejo.recoleccion_id if viejo else rec.id,  # _id: sin ir a la base por cada fila
            )
        )
    Precio.objects.bulk_create(
        filas, batch_size=2000, update_conflicts=True, unique_fields=["serie", "mes"],
        update_fields=["precio_fuente", "precio_base", "estado", "unidad_real", "motivo", "detalle", "gemela"],
    )
    CambioDeFuente.objects.bulk_create(
        CambioDeFuente(precio_id=i, recoleccion=rec, antes=a, despues=b) for i, (a, b) in cambios.items()
    )
    rec.leidos, rec.cambiados = len(datos), len(cambios)


def copia(contenido):
    """La fuente siempre publica la serie entera: alcanza con guardar su archivo."""
    return contenido
