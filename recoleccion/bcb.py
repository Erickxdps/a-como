"""Indice de precios al consumidor: lo calcula el INE y el Banco Central publica cada mes.

El historial hasta junio de 2026 es el de FAOSTAT (datos/crudos/bcb.csv), porque la tabla del Banco Central
cambia de base en enero de 2018 (de 171 pasa a 101), repite junio de 2022 y le faltan ocho meses. De aqui
solo salen los meses nuevos, y cada uno se controla con la variacion a 12 meses que trae la misma tabla.
"""

import csv
import html
import io
import re
from datetime import date
from decimal import Decimal

from django.utils import timezone

from precios.models import Indicador, ValorIndicador

from .catalogo import CATALOGO
from .constancia import ArchivoRaro
from .descarga import bajar

DIRECCION = (
    "https://www.bcb.gob.bo/librerias/indicadores/inflacion/anteriores.php"
    "?sdd=1&smm=1&saa={desde}&edd=31&emm=12&eaa={hasta}&Button=Ver&qlist=1"
)
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
FILA = re.compile(r"\d{1,2} de (\w+) (\d{4}) (\d+,\d+) -?\d+,\d+ % (-?\d+,\d+) %")
COLUMNAS = ["mes", "ipc", "variacion_anual"]
TOLERANCIA = Decimal("0.2")  # puntos de diferencia por redondeo


def leer_tabla(pagina):
    texto = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", pagina)))
    filas = [
        (f"{anio}-{MESES.index(mes.lower()) + 1:02}", indice.replace(",", "."), anual.replace(",", "."))
        for mes, anio, indice, anual in FILA.findall(texto) if mes.lower() in MESES
    ]
    if not filas:
        raise ArchivoRaro("La tabla del Banco Central ya no tiene la misma forma")
    return filas


def escribir(filas):
    salida = io.StringIO()
    hoja = csv.writer(salida, lineterminator="\n")
    hoja.writerow(COLUMNAS)
    hoja.writerows(sorted(filas))
    return salida.getvalue().encode()


def traer(bajar=bajar):
    anio = timezone.localdate().year
    return escribir(leer_tabla(bajar(DIRECCION.format(desde=anio - 1, hasta=anio)).decode("utf-8", "replace")))


def guardar(rec, contenido, ultima):
    hoja = csv.DictReader(io.StringIO(contenido.decode("utf-8")))
    if hoja.fieldnames != COLUMNAS:
        raise ArchivoRaro(f"Las columnas deben ser {', '.join(COLUMNAS)}")
    ficha = CATALOGO["bcb"]["indicadores"][0]
    indicador, _ = Indicador.objects.update_or_create(
        slug=ficha["slug"], defaults={"nombre": ficha["nombre"], "fuente": rec.fuente}
    )
    guardados = dict(indicador.valores.values_list("fecha", "valor"))
    valores, aceptados, dudosos = dict(guardados), {}, []
    for f in hoja:
        rec.leidos += 1
        mes, valor = date.fromisoformat(f"{f['mes']}-01"), Decimal(f["ipc"])
        if f["variacion_anual"]:
            antes = valores.get(mes.replace(year=mes.year - 1))
            if not antes or abs((valor / antes - 1) * 100 - Decimal(f["variacion_anual"])) > TOLERANCIA:
                dudosos.append(f["mes"])
                continue
        aceptados[mes] = valores[mes] = valor
    if not aceptados:
        raise ArchivoRaro("Ningun mes cuadra con su variacion a 12 meses: puede haber cambiado la base del indice")
    rec.nuevos = len(aceptados.keys() - guardados.keys())
    rec.cambiados = sum(guardados.get(mes, valor) != valor for mes, valor in aceptados.items())
    if dudosos:
        rec.mensaje = f"No cuadran con su variacion a 12 meses: {', '.join(dudosos)}"[:500]
    ValorIndicador.objects.bulk_create(
        [ValorIndicador(indicador=indicador, fecha=mes, valor=valor) for mes, valor in aceptados.items()],
        update_conflicts=True, unique_fields=["indicador", "fecha"], update_fields=["valor"],
    )


def copia(contenido):
    """Los meses ya aceptados van sin la variacion: no hace falta volver a controlarlos."""
    valores = ValorIndicador.objects.filter(indicador__slug="ipc").values_list("fecha", "valor")
    return escribir((f"{mes:%Y-%m}", f"{valor:.4f}", "") for mes, valor in valores)
