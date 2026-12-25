"""Los casos más claros para mostrar en la página, con los números sacados de los datos."""

from collections.abc import Iterable

from calidad.modelo import Dato, Veredicto, numero_de_mes
from calidad.oficial import originales

FIDEO_LA_PAZ = "Noodles (short)|Pound|Retail|La Paz City"
POLLO_SUCRE = "Meat (chicken, whole)|KG|Retail|Sucre"
PAPA_COCHABAMBA = "Potatoes (Irish, imilla)|KG|Retail|Cochabamba City"
POLLO_LA_PAZ = "Meat (chicken, whole)|KG|Retail|La Paz City"
RES_TARIJA = "Meat (beef, chops with bones)|KG|Retail|Tarija City"
AZUCAR_COBIJA = "Sugar|Pound|Retail|Cobija"
AZUCAR_SUCRE = "Sugar|Pound|Retail|Sucre"
PAN_TRINIDAD = "Bread (wheat)|Unit|Retail|Trinidad"
ARROZ_TRINIDAD = "Rice (long grain)|KG|Retail|Trinidad"

# "otra" dice con qué se compara: otra serie de la fuente, el mismo precio ya convertido (None) o el
# producto que publicó el INE en esa ciudad, escrito como ("INE", producto).
# "marca" es la palabra que va en las filas que hay que mirar: "el mismo" si los dos números son iguales,
# cualquier otra si son distintos.
# "contar" elige los datos del caso por (serie, motivo); None en la serie son todas.
CASOS = [
    {
        "titulo": "El fideo que valía lo mismo que un pollo",
        "detalle": "En {n} meses el fideo de La Paz trae el precio del pollo de Sucre, casi siempre "
                   "con los mismos centavos. Parecen filas mezcladas: esos meses se apartan.",
        "producto": "Fideo corto", "ciudad": "La Paz",
        "serie": FIDEO_LA_PAZ, "otra": POLLO_SUCRE, "marca": "el mismo",
        "contar": (FIDEO_LA_PAZ, ("copia_de_otra_serie", "distinto_del_original")),
        "meses": ["2018-08", "2018-09", "2018-10", "2018-11", "2018-12"],
        "etiqueta_fuente": "Fideo en La Paz", "etiqueta_otra": "Pollo en Sucre",
    },
    {
        "titulo": "Un kilo de papa a 42 bolivianos",
        "detalle": "La base dice «kilo», pero es el precio de la arroba, que trae 11,5 kilos. "
                   "Se convirtieron {n} meses.",
        "producto": "Papa imilla", "ciudad": "Cochabamba",
        "serie": PAPA_COCHABAMBA, "otra": None, "marca": "corregido",
        "contar": (PAPA_COCHABAMBA, ("etiqueta_equivocada",)),
        "meses": ["2018-01", "2018-02", "2018-03", "2018-04"],
        "etiqueta_fuente": "Como «kilo» en la base", "etiqueta_otra": "Por kilo de verdad",
    },
    {
        "titulo": "Un noviembre con los precios de diciembre",
        "detalle": "En noviembre de 2025 el pollo de La Paz costó 24,70, pero la base trae 20,94, que es el "
                   "precio de diciembre. Pasa con todos los productos en las nueve ciudades: ese mes queda vacío.",
        "producto": "Todos los productos", "ciudad": "Todo el país",
        "serie": POLLO_LA_PAZ, "otra": ("INE", "Carne de pollo entero"), "marca": "distinto",
        "contar": (None, ("precios_de_otro_mes",), "2025-11"),
        "meses": ["2025-09", "2025-10", "2025-11", "2025-12", "2026-01"],
        "etiqueta_fuente": "Pollo, en la base", "etiqueta_otra": "Pollo, según el INE",
    },
    {
        "titulo": "La carne que cambió de corte sin avisar",
        "detalle": "En junio de 2021 la carne «con hueso» de Tarija salta de 31 a 39 bolivianos. No subió: "
                   "desde ahí es el precio de la pulpa corriente. Aquí van separadas; son {n} meses de pulpa.",
        "producto": "Carne de res", "ciudad": "Tarija",
        "serie": RES_TARIJA, "otra": ("INE", "Carne de res pulpa corriente"), "marca": "el mismo",
        "contar": (RES_TARIJA, ("otro_producto",)),
        "meses": ["2021-03", "2021-04", "2021-05", "2021-06", "2021-07"],
        "etiqueta_fuente": "«Con hueso», en la base", "etiqueta_otra": "Pulpa, según el INE",
    },
    {
        "titulo": "Cobija con el azúcar de Sucre",
        "detalle": "En {n} meses las dos ciudades traen el mismo número, centavo por centavo. "
                   "Sucre se registra desde antes, así que se aparta Cobija.",
        "producto": "Azúcar", "ciudad": "Cobija",
        "serie": AZUCAR_COBIJA, "otra": AZUCAR_SUCRE, "marca": "el mismo",
        "contar": (AZUCAR_COBIJA, ("copia_de_otra_serie",)),
        "meses": ["2025-05", "2025-06", "2025-07", "2025-08", "2025-09"],
        "etiqueta_fuente": "Azúcar en Cobija", "etiqueta_otra": "Azúcar en Sucre",
    },
    {
        "titulo": "Un pan de 7 bolivianos por un solo mes",
        "detalle": "El pan de Trinidad estuvo años a 0,50. En septiembre de 2020 aparece a 7,31, el "
                   "mismo número que el arroz de esa ciudad, y al mes siguiente vuelve a 0,50.",
        "producto": "Pan", "ciudad": "Trinidad",
        "serie": PAN_TRINIDAD, "otra": ARROZ_TRINIDAD, "marca": "el mismo",
        "contar": (PAN_TRINIDAD, ("distinto_del_original",)),
        "meses": ["2020-07", "2020-08", "2020-09", "2020-10", "2020-11"],
        "etiqueta_fuente": "Pan en Trinidad", "etiqueta_otra": "Arroz en Trinidad",
    },
]


def _del_original(serie, origen, producto):
    ciudad = serie.split("|")[3]
    original, = (o for o in originales()[ciudad] if (o.origen, o.producto) == (origen, producto))
    return original.precios


def casos_para_la_pagina(datos: Iterable[Dato], veredictos: Iterable[Veredicto]) -> list[dict]:
    """Del más claro al menos claro. Un caso que ya no aparece en los datos no se muestra."""
    fuente = {(d.serie, d.mes): d.precio for d in datos}
    veredictos = list(veredictos)
    convertido = {(v.serie, v.mes): v.precio_base for v in veredictos}

    def otra(caso, mes):
        if caso["otra"] is None:
            return convertido.get((caso["serie"], mes))
        if isinstance(caso["otra"], tuple):
            return _del_original(caso["serie"], *caso["otra"]).get(numero_de_mes(mes))
        return fuente.get((caso["otra"], mes))

    def numeros(precios):  # float porque aquí solo se dibujan; las cuentas se hicieron con Decimal
        return [None if p is None else float(p) for p in precios]

    listos = []
    for caso in CASOS:
        serie, motivos, *mes = caso["contar"]
        cuantos = sum(v.motivo in motivos and serie in (None, v.serie) and (not mes or v.mes == mes[0])
                      for v in veredictos)
        if not cuantos:
            continue
        listos.append({
            "titulo": caso["titulo"],
            "detalle": caso["detalle"].format(n=cuantos),
            "producto": caso["producto"],
            "ciudad": caso["ciudad"],
            "datos": cuantos,
            "ejemplo": {
                "meses": caso["meses"],
                "fuente": numeros(fuente.get((caso["serie"], mes)) for mes in caso["meses"]),
                "otra": numeros(otra(caso, mes) for mes in caso["meses"]),
                "etiqueta_fuente": caso["etiqueta_fuente"],
                "etiqueta_otra": caso["etiqueta_otra"],
                "marca": caso["marca"],
            },
        })
    return listos
