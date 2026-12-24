"""Comparación con otra fuente: los precios mayoristas del SIIP (Ministerio de Producción).

Un precio de tienda tiene que ser algo mayor que el mayorista del mismo producto y ciudad. Si sale
la mitad o el triple, la unidad está mal. El módulo `calidad` no usa el SIIP: aquí solo se comprueba.
"""

from collections import defaultdict
from statistics import median

import pytest

from calidad import revisar
from calidad.informe import leer_csv

# Mediana del año, en bolivianos por kilo, litro o unidad, de 2019 a 2026. «-» es menos de 6 meses.
# Producto con el nombre del PMA. Papa: huaycha; res: en gancho; arroz: de primera.
MAYORISTA = {
    ("Meat (chicken, whole)", "Cobija"): "13.00 - 14.25 16.00 15.75 - - -",
    ("Meat (chicken, whole)", "Cochabamba City"): "11.82 12.64 13.01 11.82 13.31 13.13 19.80 -",
    ("Meat (chicken, whole)", "La Paz City"): "12.66 13.14 13.51 12.71 14.13 13.55 19.26 19.88",
    ("Meat (chicken, whole)", "Oruro City"): "12.57 12.73 14.25 12.73 13.99 13.95 21.86 -",
    ("Meat (chicken, whole)", "Potosi"): "14.06 13.72 14.00 13.36 14.28 14.36 22.42 -",
    ("Meat (chicken, whole)", "Santa Cruz City"): "10.80 11.08 12.41 11.46 12.76 13.16 18.81 13.65",
    ("Meat (chicken, whole)", "Sucre"): "12.91 12.65 13.65 13.12 14.85 13.99 22.54 -",
    ("Meat (chicken, whole)", "Tarija City"): "12.50 12.25 13.00 13.50 13.26 13.70 21.57 -",
    ("Meat (chicken, whole)", "Trinidad"): "13.29 - 13.57 12.37 14.29 12.74 - -",
    ("Meat (beef, chops with bones)", "Cobija"): "17.30 - 23.00 24.00 23.00 - - -",
    ("Meat (beef, chops with bones)", "Cochabamba City"): "20.56 21.12 22.00 22.62 23.00 23.56 42.58 -",
    ("Meat (beef, chops with bones)", "La Paz City"): "21.50 21.24 21.18 22.57 23.16 24.00 - 43.39",
    ("Meat (beef, chops with bones)", "Oruro City"): "23.85 22.94 22.03 24.00 24.00 24.08 43.55 -",
    ("Meat (beef, chops with bones)", "Potosi"): "21.00 21.00 22.00 24.00 24.00 24.00 41.61 -",
    ("Meat (beef, chops with bones)", "Santa Cruz City"): "19.12 19.40 19.00 18.00 21.00 21.99 37.88 41.00",
    ("Meat (beef, chops with bones)", "Sucre"): "22.80 20.93 23.11 24.02 24.32 25.50 41.43 -",
    ("Meat (beef, chops with bones)", "Tarija City"): "22.30 19.44 22.29 22.50 20.00 21.00 40.71 -",
    ("Meat (beef, chops with bones)", "Trinidad"): "16.50 - 18.00 18.00 18.91 18.79 - -",
    ("Rice", "Cochabamba City"): "6.27 6.30 6.09 5.81 5.80 8.26 12.90 -",
    ("Rice", "La Paz City"): "6.81 6.67 6.26 6.20 6.14 7.37 12.70 12.32",
    ("Rice", "Oruro City"): "6.30 6.72 6.92 6.53 6.52 7.68 12.21 -",
    ("Rice", "Potosi"): "5.95 5.79 5.87 6.09 6.14 8.16 11.86 -",
    ("Rice", "Santa Cruz City"): "6.09 6.35 5.82 5.74 5.73 7.52 11.95 9.35",
    ("Rice", "Sucre"): "5.76 5.87 5.87 6.09 6.52 6.68 12.56 -",
    ("Rice", "Tarija City"): "7.17 4.78 6.23 6.26 6.30 7.55 11.58 -",
    ("Rice", "Trinidad"): "4.05 - 4.38 4.34 4.39 5.18 - -",
    ("Sugar", "Cochabamba City"): "3.51 3.52 3.12 4.04 4.98 5.53 5.81 -",
    ("Sugar", "La Paz City"): "3.51 3.47 3.15 4.19 5.12 5.68 5.75 5.22",
    ("Sugar", "Oruro City"): "3.70 3.70 3.38 4.23 5.23 5.84 5.85 -",
    ("Sugar", "Potosi"): "3.59 3.49 3.17 4.23 5.30 5.54 6.12 -",
    ("Sugar", "Santa Cruz City"): "3.45 3.25 3.00 3.88 4.94 5.29 5.46 5.13",
    ("Sugar", "Sucre"): "3.37 3.30 3.10 4.00 5.10 5.58 5.65 -",
    ("Sugar", "Tarija City"): "3.48 3.52 3.06 4.57 5.13 5.54 5.94 -",
    ("Sugar", "Trinidad"): "4.73 - 4.02 4.14 5.20 5.36 - -",
    ("Noodles (short)", "Cobija"): "7.83 - - 8.18 8.78 - - -",
    ("Noodles (short)", "Cochabamba City"): "5.94 6.09 6.09 6.96 8.11 8.32 12.00 -",
    ("Noodles (short)", "La Paz City"): "6.52 6.33 6.26 6.96 8.27 8.27 12.20 11.32",
    ("Noodles (short)", "Oruro City"): "6.78 6.71 6.74 7.41 7.71 7.94 11.26 -",
    ("Noodles (short)", "Potosi"): "6.09 6.09 6.09 7.39 8.21 8.26 12.22 -",
    ("Noodles (short)", "Santa Cruz City"): "6.35 6.77 6.09 6.96 7.39 7.83 11.55 11.78",
    ("Noodles (short)", "Sucre"): "6.09 6.09 6.96 7.61 7.83 7.83 12.55 -",
    ("Noodles (short)", "Tarija City"): "6.52 6.52 7.39 8.26 8.26 8.35 11.75 -",
    ("Noodles (short)", "Trinidad"): "6.52 - 4.78 7.90 8.25 8.47 - -",
    ("Wheat flour", "Cobija"): "- - - 5.41 5.60 - - -",
    ("Wheat flour", "Cochabamba City"): "3.80 3.80 3.91 4.95 5.01 5.02 - -",
    ("Wheat flour", "La Paz City"): "3.95 3.92 3.82 5.16 5.62 5.26 8.32 7.42",
    ("Wheat flour", "Oruro City"): "- - - - - - 8.82 -",
    ("Wheat flour", "Santa Cruz City"): "4.00 4.10 4.10 5.39 5.72 5.53 8.58 7.13",
    ("Wheat flour", "Sucre"): "- - - 5.22 5.22 5.22 - -",
    ("Wheat flour", "Trinidad"): "4.67 - 4.12 5.40 5.20 5.11 - -",
    ("Potatoes (Irish, imilla)", "Cobija"): "5.95 - 5.02 5.96 6.82 - - -",
    ("Potatoes (Irish, imilla)", "Cochabamba City"): "3.13 2.76 2.32 3.05 3.99 3.28 3.68 -",
    ("Potatoes (Irish, imilla)", "La Paz City"): "3.35 3.13 2.76 3.29 5.13 4.08 4.42 6.77",
    ("Potatoes (Irish, imilla)", "Oruro City"): "3.17 2.95 2.75 3.35 4.77 3.57 4.27 -",
    ("Potatoes (Irish, imilla)", "Potosi"): "2.98 3.38 2.43 3.43 4.71 4.16 3.74 -",
    ("Potatoes (Irish, imilla)", "Santa Cruz City"): "2.82 2.56 2.48 3.17 4.20 3.90 4.19 5.32",
    ("Potatoes (Irish, imilla)", "Sucre"): "2.94 2.88 2.58 3.09 4.54 3.77 3.78 -",
    ("Potatoes (Irish, imilla)", "Trinidad"): "3.95 - 3.48 4.27 4.98 6.04 - -",
    ("Eggs", "Cobija"): "0.70 - - 0.69 0.93 - - -",
    ("Eggs", "Cochabamba City"): "0.60 0.65 0.65 0.61 0.87 0.90 0.95 -",
    ("Eggs", "La Paz City"): "0.70 0.83 0.65 0.72 0.96 1.02 1.09 -",
    ("Eggs", "Oruro City"): "0.60 0.66 0.58 0.65 0.87 0.91 1.10 -",
    ("Eggs", "Potosi"): "0.70 0.67 0.63 0.68 0.87 0.92 1.04 -",
    ("Eggs", "Santa Cruz City"): "0.60 0.66 0.60 0.63 0.89 0.90 0.93 -",
    ("Eggs", "Sucre"): "0.70 0.66 0.72 0.63 0.82 0.90 0.98 -",
    ("Eggs", "Tarija City"): "0.60 0.60 0.70 0.70 0.80 0.97 0.96 -",
    ("Eggs", "Trinidad"): "0.45 - 0.55 0.60 0.95 0.93 - -",
    ("Milk (non-pasteurized)", "Cochabamba City"): "6.03 6.03 5.97 5.71 5.71 5.86 7.56 -",
    ("Milk (non-pasteurized)", "La Paz City"): "6.03 6.03 6.03 6.03 6.03 6.03 7.79 -",
    ("Milk (non-pasteurized)", "Oruro City"): "5.92 5.92 6.06 6.16 6.13 6.13 8.41 -",
    ("Milk (non-pasteurized)", "Potosi"): "6.34 6.34 6.08 6.03 6.13 6.13 7.34 -",
    ("Milk (non-pasteurized)", "Santa Cruz City"): "6.03 6.03 5.81 6.03 5.97 6.08 7.27 -",
    ("Milk (non-pasteurized)", "Sucre"): "5.81 6.13 5.81 5.71 5.92 5.92 - -",
    ("Milk (non-pasteurized)", "Tarija City"): "5.29 4.76 5.62 5.62 5.00 5.16 7.58 -",
    ("Milk (non-pasteurized)", "Trinidad"): "6.24 - 6.87 6.77 6.55 6.61 - -",
    ("Maize (yellow)", "Cobija"): "1.75 - 2.17 2.72 2.39 - - -",
    ("Maize (yellow)", "Cochabamba City"): "1.77 1.96 1.96 2.39 2.10 2.29 3.37 -",
    ("Maize (yellow)", "La Paz City"): "2.40 2.78 2.82 3.06 3.12 2.94 3.82 4.55",
    ("Maize (yellow)", "Oruro City"): "1.77 2.34 3.03 3.27 2.92 2.63 3.90 -",
    ("Maize (yellow)", "Potosi"): "2.61 2.61 2.61 3.26 2.71 2.61 4.90 -",
    ("Maize (yellow)", "Santa Cruz City"): "1.34 1.49 1.65 2.11 1.74 1.96 2.68 2.65",
    ("Maize (yellow)", "Sucre"): "1.63 1.74 1.74 3.79 3.91 3.31 3.26 -",
    ("Maize (yellow)", "Tarija City"): "1.41 1.59 1.63 1.89 1.95 1.94 3.21 -",
    ("Maize (yellow)", "Trinidad"): "1.85 - 2.01 2.50 2.65 2.35 - -",}

LIMITES = (0.95, 2.2)
LIMITES_PROPIOS = {
    # El PMA sigue la leche cruda y el SIIP la leche envasada, que es más cara.
    "Milk (non-pasteurized)": (0.65, 1.1),
    # El SIIP sigue solo el huevo grande.
    "Eggs": (0.9, 2.2),
}

# Lo que queda fuera de los límites. Si aparece algo más, la prueba falla.
EXCEPCIONES = {
    # El arroz grano largo de Tarija es más barato que el «de primera» del SIIP.
    ("Rice", "Tarija City", 2019), ("Rice", "Tarija City", 2022), ("Rice", "Tarija City", 2023),
    # Unidad en duda: como libra sale alto estos dos años y como kilo sale bajo los demás.
    ("Maize (yellow)", "Oruro City", 2019), ("Maize (yellow)", "Oruro City", 2020),
}


@pytest.fixture(scope="module")
def datos():
    return leer_csv()


def razones(veredictos):
    """(producto, ciudad, año) -> precio de tienda publicado / precio mayorista."""
    tienda = defaultdict(list)
    for v in veredictos:
        producto, _, tipo, ciudad = v.serie.split("|")
        if v.precio_base is not None and tipo == "Retail":
            nombre = "Rice" if producto.startswith("Rice") else producto
            tienda[nombre, ciudad, v.mes[:4]].append(float(v.precio_base))
    resultado = {}
    for (producto, ciudad), linea in MAYORISTA.items():
        for anio, precio in zip(range(2019, 2027), linea.split(), strict=True):
            publicados = tienda.get((producto, ciudad, str(anio)))
            if precio != "-" and publicados:
                resultado[producto, ciudad, anio] = median(publicados) / float(precio)
    return resultado


def fuera(veredictos):
    malas = set()
    for clave, razon in razones(veredictos).items():
        minimo, maximo = LIMITES_PROPIOS.get(clave[0], LIMITES)
        if not minimo <= razon <= maximo:
            malas.add(clave)
    return malas


def test_lo_publicado_cuadra_con_el_mayorista(datos):
    veredictos = revisar(datos)
    assert len(razones(veredictos)) > 400
    assert fuera(veredictos) == EXCEPCIONES


def test_sin_las_decisiones_de_unidad_no_cuadra(datos):
    assert len(fuera(revisar(datos, decisiones=[]))) > 100
