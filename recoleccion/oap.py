"""Precios al por menor, por dia, del Observatorio Agroambiental y Productivo (Ministerio de Producción).

Es el CSV que dibuja su propio visor: 19 productos en El Alto, Cochabamba y Santa Cruz. Trae solo los
ultimos seis dias habiles, asi que hay que pasar seguido y guardar lo que se va leyendo.
"""

import csv
import io
from datetime import datetime
from decimal import Decimal, InvalidOperation

from calidad.diarios import revisar_dias_sin_meses

from . import mercado
from .catalogo import CATALOGO, nombres_de_ciudades
from .constancia import ArchivoRaro
from .descarga import bajar

DIRECCION = "https://oap.produccion.gob.bo/wp-content/plugins/dashboard-precios/html/datos_index.csv"
COLUMNAS = ["fecha", "departamento", "producto", "unidad_medida", "precio"]


def leer_csv(contenido):
    """Pasa el CSV del visor a filas (producto, ciudad, periodo, fecha, precio)."""
    hoja = csv.DictReader(io.StringIO(contenido.decode("utf-8-sig")))
    if hoja.fieldnames != COLUMNAS:
        raise ArchivoRaro(f"Las columnas ahora son {hoja.fieldnames}")
    productos = {p["titulo"]: p for p in CATALOGO["oap"]["productos"]}
    lugares, filas = nombres_de_ciudades("oap"), []
    for n, f in enumerate(hoja, start=2):
        producto = productos.get(" ".join((f["producto"] or "").split()))
        if not producto:  # un producto nuevo no se publica hasta ponerlo en el catalogo
            continue
        if f["unidad_medida"] != producto["unidad_fuente"]:
            raise ArchivoRaro(f"{producto['titulo']}: la unidad ahora es {f['unidad_medida']!r}")
        if f["departamento"] not in lugares:
            raise ArchivoRaro(f"Ciudad que no esta en el catalogo: {f['departamento']!r}")
        try:
            fecha, precio = datetime.strptime(f["fecha"], "%d/%m/%Y").date(), Decimal(f["precio"])
        except (InvalidOperation, TypeError, ValueError):
            raise ArchivoRaro(f"Fila {n}: {f}") from None
        if precio:  # un cero es «sin dato»
            filas.append((producto["slug"], lugares[f["departamento"]], "dia", fecha, precio))
    if not filas:
        raise ArchivoRaro("El archivo no trae precios")
    return filas


def traer(bajar=bajar):
    return mercado.escribir(leer_csv(bajar(DIRECCION)))


def guardar(rec, contenido, ultima):
    mercado.guardar(rec, contenido, lambda meses, dias: ({}, revisar_dias_sin_meses(dias)))


def copia(contenido):
    return mercado.copia("oap")
