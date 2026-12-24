"""Arma en un solo JSON todo lo que necesita la pagina. La forma esta en docs/CONTRATO.md."""

from collections import Counter, defaultdict
from datetime import timedelta
from statistics import mean

from django.db.models import Count, Max
from django.utils import timezone

from calidad import Dato, Veredicto, casos_para_la_pagina
from precios.models import (
    Ciudad,
    Fuente,
    Indicador,
    Precio,
    PrecioMayorista,
    PrecioPublicado,
    Producto,
    ProductoMayorista,
)

DIAS_BUENOS = 8  # con tantos dias buenos, el promedio del mes se calcula aqui y no se usa el de la fuente


def meses_entre(desde, hasta):
    """Cantidad de meses de `desde` a `hasta`, contando los dos."""
    return (hasta.year - desde.year) * 12 + hasta.month - desde.month + 1


def linea(puntos, ultimo):
    """Pasa [(mes, valor)] a una lista mes a mes, con None donde no hay dato."""
    desde = puntos[0][0]
    valores = [None] * meses_entre(desde, ultimo)
    for mes, valor in puntos:
        valores[meses_entre(desde, mes) - 1] = round(float(valor), 2)
    return {"desde": f"{desde:%Y-%m}", "valores": valores}


def datos_y_veredictos():
    """Reconstruye desde la base lo que reviso el modulo de calidad."""
    datos, veredictos = [], []
    for p in Precio.objects.select_related("serie", "gemela").order_by("serie__clave", "mes").iterator():
        producto, unidad, tipo, ciudad = p.serie.clave.split("|")
        mes = f"{p.mes:%Y-%m}"
        datos.append(Dato(p.serie.clave, producto, ciudad, unidad, tipo, mes, p.precio_fuente))
        veredictos.append(
            Veredicto(p.serie.clave, mes, p.estado, p.unidad_real, p.precio_base, p.motivo, p.detalle,
                      p.gemela.clave if p.gemela else None)
        )
    return datos, veredictos


def meses_mayoristas(meses, dias):
    """El promedio que publica la fuente incluye los dias malos: si hay dias buenos de sobra, se calcula de nuevo."""
    por_mes = defaultdict(list)
    for dia, precio in dias.items():
        por_mes[dia.replace(day=1)].append(precio)
    propios = {mes: mean(precios) for mes, precios in por_mes.items() if len(precios) >= DIAS_BUENOS}
    return sorted((meses | propios).items())


def mayorista():
    series = defaultdict(lambda: {"mes": {}, "dia": {}})
    apartados, ultimos, leidos = Counter(), {}, 0
    for prod, ciud, periodo, fecha, precio in PrecioMayorista.objects.order_by(
        "producto__orden", "ciudad__orden", "fecha"
    ).values_list("producto__slug", "ciudad__slug", "periodo", "fecha", "precio_base"):
        leidos += 1
        if precio is None:
            apartados[(prod, ciud)] += 1
            continue
        series[(prod, ciud)][periodo][fecha] = precio
        if periodo == "dia":
            ultimos[prod] = max(fecha, ultimos.get(prod, fecha))
    if not ultimos:
        return None
    lista = []
    for (prod, ciud), s in series.items():
        meses = meses_mayoristas(s["mes"], s["dia"])
        historia = linea(meses, meses[-1][0]) if meses else {"desde": None, "valores": []}
        desde = ultimos[prod] - timedelta(days=30) if prod in ultimos else None
        lista.append({
            "producto": prod, "ciudad": ciud, "desde": historia["desde"], "meses": historia["valores"],
            "dias": [[f"{d:%Y-%m-%d}", round(float(v), 2)] for d, v in s["dia"].items() if d >= desde],
            "apartados": apartados[(prod, ciud)],
        })
    return {
        "fuente": "siip",
        "ultimo_dia": f"{max(ultimos.values()):%Y-%m-%d}",
        "leidos": leidos,
        "apartados": apartados.total(),
        "productos": [
            {"slug": p.slug, "nombre": p.nombre, "categoria": p.categoria, "unidad": p.unidad, "venta": p.venta,
             "contenido": float(p.contenido), "minorista": p.minorista.slug if p.minorista else None,
             "ultimo_dia": f"{ultimos[p.slug]:%Y-%m-%d}"}
            for p in ProductoMayorista.objects.select_related("minorista") if p.slug in ultimos
        ],
        "series": [s for s in lista if s["producto"] in ultimos],
    }


def armar():
    ultimo = PrecioPublicado.objects.aggregate(m=Max("mes"))["m"]
    puntos = defaultdict(list)
    for prod, ciud, mes, precio in PrecioPublicado.objects.order_by("producto__orden", "ciudad__orden", "mes").values_list(
        "producto__slug", "ciudad__slug", "mes", "precio"
    ):
        puntos[(prod, ciud)].append((mes, precio))

    senalados = defaultdict(Counter)
    for f in (
        Precio.objects.filter(serie__producto__isnull=False).exclude(estado="ok")
        .values("serie__producto__slug", "serie__ciudad__slug", "estado").annotate(n=Count("id")).order_by()
    ):
        senalados[(f["serie__producto__slug"], f["serie__ciudad__slug"])][f["estado"]] = f["n"]

    series = []
    for (prod, ciud), lista in puntos.items():
        historia = linea(lista, ultimo)
        cuenta = senalados[(prod, ciud)]
        series.append({"producto": prod, "ciudad": ciud, "desde": historia["desde"], "precios": historia["valores"],
                       "apartados": cuenta["apartada"], "convertidos": cuenta["convertida"]})

    estados = Counter(dict(Precio.objects.values_list("estado").annotate(n=Count("id")).order_by()))
    publicados = sum(len(v) for v in puntos.values())
    con_datos = {p for p, _ in puntos}
    return {
        "version": 1,
        "generado": f"{timezone.localdate():%Y-%m-%d}",
        "ultimo_mes": f"{ultimo:%Y-%m}" if ultimo else None,
        "fuentes": list(Fuente.objects.values("slug", "nombre", "url", "licencia", "atribucion")),
        "ciudades": [
            {"slug": c.slug, "nombre": c.nombre, "departamento": c.departamento,
             "lat": float(c.latitud), "lon": float(c.longitud)}
            for c in Ciudad.objects.all()
        ],
        "productos": [
            {"slug": p.slug, "nombre": p.nombre, "categoria": p.categoria, "unidad": p.unidad, "nota": p.nota}
            for p in Producto.objects.all() if p.slug in con_datos
        ],
        "series": series,
        "mayorista": mayorista(),
        "indicadores": {"ipc": None, "dolar": None} | {i.slug: _indicador(i) for i in Indicador.objects.all()},
        "calidad": {
            "leidos": estados.total(),
            "publicados": publicados,
            "convertidos": estados["convertida"],
            "apartados": estados["apartada"],
            "sin_usar": estados.total() - estados["apartada"] - publicados,
            "casos": casos_para_la_pagina(*datos_y_veredictos()),
        },
    }


def _indicador(ind):
    puntos = list(ind.valores.values_list("fecha", "valor"))
    if not puntos:
        return None
    return linea(puntos, puntos[-1][0]) | {"nombre": ind.nombre, "fuente": ind.fuente.slug}
