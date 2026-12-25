"""Arma en un solo JSON todo lo que necesita la pagina. La forma esta en docs/CONTRATO.md."""

from collections import Counter, defaultdict
from datetime import timedelta
from statistics import mean

from django.db.models import Count, Max, Q
from django.db.models.functions import Coalesce
from django.utils import timezone

from calidad import Dato, Veredicto, casos_para_la_pagina
from calidad.oficial import comprobar
from precios.models import (
    Ciudad,
    Fuente,
    Indicador,
    Precio,
    PrecioDeMercado,
    PrecioPublicado,
    Producto,
    ProductoDeMercado,
)
from recoleccion.catalogo import CATALOGO

DIAS_BUENOS = 8  # con tantos dias buenos, el promedio del mes se calcula aqui y no se usa el de la fuente


def meses_entre(desde, hasta):
    """Cantidad de meses de `desde` a `hasta`, contando los dos."""
    return (hasta.year - desde.year) * 12 + hasta.month - desde.month + 1


def linea(puntos, ultimo, decimales=2):
    """Pasa [(mes, valor)] a una lista mes a mes, con None donde no hay dato."""
    desde = puntos[0][0]
    valores = [None] * meses_entre(desde, ultimo)
    for mes, valor in puntos:
        valores[meses_entre(desde, mes) - 1] = round(float(valor), decimales)
    return {"desde": f"{desde:%Y-%m}", "valores": valores}


def datos_y_veredictos():
    """Reconstruye desde la base lo que reviso el modulo de calidad."""
    datos, veredictos = [], []
    precios = Precio.objects.select_related("serie", "gemela", "producto_real").order_by("serie__clave", "mes")
    for p in precios.iterator():
        producto, unidad, tipo, ciudad = p.serie.clave.split("|")
        mes = f"{p.mes:%Y-%m}"
        datos.append(Dato(p.serie.clave, producto, ciudad, unidad, tipo, mes, p.precio_fuente))
        veredictos.append(
            Veredicto(p.serie.clave, mes, p.estado, p.unidad_real, p.precio_base, p.motivo, p.detalle,
                      p.gemela.clave if p.gemela else None, p.producto_real.slug if p.producto_real else "")
        )
    return datos, veredictos


def promedios_del_mes(meses, dias):
    """El promedio que publica la fuente, o uno propio si hay dias buenos de sobra para calcularlo."""
    por_mes = defaultdict(list)
    for dia, precio in dias.items():
        por_mes[dia.replace(day=1)].append(precio)
    propios = {mes: mean(precios) for mes, precios in por_mes.items() if len(precios) >= DIAS_BUENOS}
    return sorted((meses | propios).items())


def dia_a_dia(fuente):
    """Los precios por dia del OAP (al por menor) o del SIIP (al por mayor), o None si no hay."""
    tipo = CATALOGO[fuente]["tipo"]
    series = defaultdict(lambda: {"mes": {}, "dia": {}})
    apartados, ultimos, leidos = Counter(), {}, 0
    for prod, ciud, periodo, fecha, precio in PrecioDeMercado.objects.filter(producto__tipo=tipo).order_by(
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
        if prod not in ultimos:
            continue
        meses = promedios_del_mes(s["mes"], s["dia"])
        historia = linea(meses, meses[-1][0], 4) if meses else {"desde": None, "valores": []}
        desde = ultimos[prod] - timedelta(days=30)
        lista.append({
            "producto": prod, "ciudad": ciud, "desde": historia["desde"], "meses": historia["valores"],
            "dias": [[f"{d:%Y-%m-%d}", round(float(v), 4)] for d, v in s["dia"].items() if d >= desde],
            "apartados": apartados[(prod, ciud)],
        })
    return {
        "fuente": fuente,
        "ultimo_dia": f"{max(ultimos.values()):%Y-%m-%d}",
        "leidos": leidos,
        "apartados": apartados.total(),
        "productos": [
            {"slug": p.slug, "nombre": p.nombre, "categoria": p.categoria, "unidad": p.unidad, "venta": p.venta,
             "contenido": float(p.contenido), "equivalente": p.equivalente.slug if p.equivalente else None,
             "ultimo_dia": f"{ultimos[p.slug]:%Y-%m-%d}"}
            for p in ProductoDeMercado.objects.filter(tipo=tipo).select_related("equivalente") if p.slug in ultimos
        ],
        "series": lista,
    }


def armar():
    ultimo = PrecioPublicado.objects.aggregate(m=Max("mes"))["m"]
    puntos = defaultdict(list)
    for prod, ciud, mes, precio in PrecioPublicado.objects.order_by("producto__orden", "ciudad__orden", "mes").values_list(
        "producto__slug", "ciudad__slug", "mes", "precio"
    ):
        puntos[(prod, ciud)].append((mes, precio))

    # Lo que la fuente trae de cada serie, se publique o no: asi la pagina no dice que falta algo que se aparto.
    trae = {
        (prod, ciud): {"hasta": f"{hasta:%Y-%m}", "apartados": apartados}
        for prod, ciud, hasta, apartados in Precio.objects.annotate(
            prod=Coalesce("producto_real__slug", "serie__producto__slug")
        ).order_by().values_list("prod", "serie__ciudad__slug").annotate(
            hasta=Max("mes"), apartados=Count("id", filter=Q(estado=Precio.Estado.APARTADA))
        )
    }
    con_otro_nombre = Precio.objects.filter(producto_real__isnull=False).values("id")
    por_serie = PrecioPublicado.objects.order_by().values_list("producto__slug", "ciudad__slug")
    convertidos = Counter(por_serie.filter(estado=Precio.Estado.CONVERTIDA))
    renombrados = Counter(por_serie.filter(id__in=con_otro_nombre))

    con_datos = {p for p, _ in puntos}
    todo_apartado = sorted(s for s in trae.keys() - puntos.keys() if s[0] in con_datos)
    series = []
    for serie in [*puntos, *todo_apartado]:
        historia = linea(puntos[serie], ultimo) if serie in puntos else {"desde": None, "valores": []}
        series.append({"producto": serie[0], "ciudad": serie[1], "desde": historia["desde"], "precios": historia["valores"],
                       **trae[serie], "convertidos": convertidos[serie], "renombrados": renombrados[serie]})

    estados = Counter(dict(Precio.objects.values_list("estado").annotate(n=Count("id")).order_by()))
    publicados = sum(len(v) for v in puntos.values())
    datos, veredictos = datos_y_veredictos()
    return {
        "version": 1,
        "generado": f"{timezone.localdate():%Y-%m-%d}",
        "ultimo_mes": f"{ultimo:%Y-%m}" if ultimo else None,
        "fuentes": sorted(
            Fuente.objects.values("slug", "nombre", "url", "licencia", "atribucion"),
            key=lambda f: list(CATALOGO).index(f["slug"]),
        ),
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
        "minorista_diario": dia_a_dia("oap"),
        "mayorista": dia_a_dia("siip"),
        "indicadores": {"ipc": None} | {i.slug: _indicador(i) for i in Indicador.objects.all()},
        "calidad": {
            "leidos": estados.total(),
            "publicados": publicados,
            "convertidos": convertidos.total(),
            "renombrados": renombrados.total(),
            "apartados": estados["apartada"],
            "sin_usar": estados.total() - estados["apartada"] - publicados,
            "comprobacion": comprobar(datos, veredictos),
            "casos": casos_para_la_pagina(datos, veredictos),
        },
    }


def _indicador(ind):
    puntos = list(ind.valores.values_list("fecha", "valor"))
    if not puntos:
        return None
    return linea(puntos, puntos[-1][0]) | {"nombre": ind.nombre, "fuente": ind.fuente.slug}
