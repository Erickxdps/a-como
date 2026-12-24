"""Los casos más claros para mostrar en la página, con los números sacados de los datos."""

from collections.abc import Iterable

from calidad.modelo import Dato, Veredicto

FIDEO_LA_PAZ = "Noodles (short)|Pound|Retail|La Paz City"
POLLO_SUCRE = "Meat (chicken, whole)|KG|Retail|Sucre"
PAPA_COCHABAMBA = "Potatoes (Irish, imilla)|KG|Retail|Cochabamba City"
HARINA_SUCRE = "Wheat flour|KG|Retail|Sucre"
AZUCAR_COBIJA = "Sugar|Pound|Retail|Cobija"
AZUCAR_SUCRE = "Sugar|Pound|Retail|Sucre"
PAN_TRINIDAD = "Bread (wheat)|Unit|Retail|Trinidad"
ARROZ_TRINIDAD = "Rice (long grain)|KG|Retail|Trinidad"
POLLO_LA_PAZ = "Meat (chicken, whole)|KG|Retail|La Paz City"
RES_LA_PAZ = "Meat (beef, chops with bones)|KG|Retail|La Paz City"

# "otra" es la serie con la que se compara; None quiere decir «el mismo precio, ya convertido».
# "todas" cuenta los datos de todas las series y no solo los de la serie del ejemplo.
CASOS = [
    {
        "titulo": "El fideo que valía lo mismo que un pollo",
        "detalle": "En {n} meses el fideo de La Paz trae el precio del pollo de Sucre, casi siempre "
                   "con los mismos centavos. Parecen filas mezcladas: esos meses se apartan.",
        "producto": "Fideo corto", "ciudad": "La Paz",
        "serie": FIDEO_LA_PAZ, "otra": POLLO_SUCRE,
        "motivos": ("copia_de_otra_serie", "salto_sin_explicacion"),
        "meses": ["2018-08", "2018-09", "2018-10", "2018-11", "2018-12"],
        "etiqueta_fuente": "Fideo en La Paz", "etiqueta_otra": "Pollo en Sucre",
    },
    {
        "titulo": "Un kilo de papa a 42 bolivianos",
        "detalle": "La fuente dice «kilo», pero es el precio de la arroba, que trae 11,5 kilos. "
                   "Se convirtieron {n} meses.",
        "producto": "Papa imilla", "ciudad": "Cochabamba",
        "serie": PAPA_COCHABAMBA, "otra": None, "motivos": ("etiqueta_equivocada",),
        "meses": ["2018-01", "2018-02", "2018-03", "2018-04"],
        "etiqueta_fuente": "Como «kilo» en la fuente", "etiqueta_otra": "Por kilo de verdad",
    },
    {
        "titulo": "La harina que se triplicó de un mes a otro",
        "detalle": "En julio de 2022 la harina de Sucre pasa de 6 a 18 bolivianos y en ninguna otra "
                   "ciudad ocurre. Desde ahí el precio parece ser por cuartilla (2,875 kilos). "
                   "Se convirtieron {n} meses.",
        "producto": "Harina de trigo", "ciudad": "Sucre",
        "serie": HARINA_SUCRE, "otra": None, "motivos": ("etiqueta_equivocada",),
        "meses": ["2022-05", "2022-06", "2022-07", "2022-08"],
        "etiqueta_fuente": "Como «kilo» en la fuente", "etiqueta_otra": "Por kilo de verdad",
    },
    {
        "titulo": "Un mes entero cargado dos veces",
        "detalle": "Los {n} precios de diciembre de 2025 son idénticos, uno por uno, a los de "
                   "noviembre. Parece un error de carga: ese mes queda vacío en toda la página.",
        "producto": "Todos los productos", "ciudad": "Todo el país",
        "serie": POLLO_LA_PAZ, "otra": RES_LA_PAZ, "motivos": ("mes_repetido",), "todas": True,
        "meses": ["2025-10", "2025-11", "2025-12", "2026-01"],
        "etiqueta_fuente": "Pollo en La Paz", "etiqueta_otra": "Carne de res en La Paz",
    },
    {
        "titulo": "Cobija con el azúcar de Sucre",
        "detalle": "En {n} meses las dos ciudades traen el mismo número, centavo por centavo. "
                   "Sucre se registra desde antes, así que se aparta Cobija.",
        "producto": "Azúcar", "ciudad": "Cobija",
        "serie": AZUCAR_COBIJA, "otra": AZUCAR_SUCRE, "motivos": ("copia_de_otra_serie",),
        "meses": ["2025-05", "2025-06", "2025-07", "2025-08", "2025-09"],
        "etiqueta_fuente": "Azúcar en Cobija", "etiqueta_otra": "Azúcar en Sucre",
    },
    {
        "titulo": "Un pan de 7 bolivianos por un solo mes",
        "detalle": "El pan de Trinidad estuvo años a 0,50. En septiembre de 2020 aparece a 7,31, el "
                   "mismo número que el arroz de esa ciudad, y al mes siguiente vuelve a 0,50.",
        "producto": "Pan", "ciudad": "Trinidad",
        "serie": PAN_TRINIDAD, "otra": ARROZ_TRINIDAD, "motivos": ("salto_sin_explicacion",),
        "meses": ["2020-07", "2020-08", "2020-09", "2020-10", "2020-11"],
        "etiqueta_fuente": "Pan en Trinidad", "etiqueta_otra": "Arroz en Trinidad",
    },
]


def casos_para_la_pagina(datos: Iterable[Dato], veredictos: Iterable[Veredicto]) -> list[dict]:
    """Del más claro al menos claro. Un caso que ya no aparece en los datos no se muestra."""
    # float porque estos números solo se dibujan; las cuentas se hicieron con Decimal.
    fuente = {(d.serie, d.mes): float(d.precio) for d in datos}
    veredictos = list(veredictos)
    convertido = {(v.serie, v.mes): float(v.precio_base) for v in veredictos
                  if v.precio_base is not None}
    listos = []
    for caso in CASOS:
        cuantos = sum(v.motivo in caso["motivos"] and (caso.get("todas") or v.serie == caso["serie"])
                      for v in veredictos)
        if not cuantos:
            continue
        otra = convertido if caso["otra"] is None else fuente
        serie_otra = caso["otra"] or caso["serie"]
        listos.append({
            "titulo": caso["titulo"],
            "detalle": caso["detalle"].format(n=cuantos),
            "producto": caso["producto"],
            "ciudad": caso["ciudad"],
            "datos": cuantos,
            "ejemplo": {
                "meses": caso["meses"],
                "fuente": [fuente.get((caso["serie"], mes)) for mes in caso["meses"]],
                "otra": [otra.get((serie_otra, mes)) for mes in caso["meses"]],
                "etiqueta_fuente": caso["etiqueta_fuente"],
                "etiqueta_otra": caso["etiqueta_otra"],
            },
        })
    return listos
