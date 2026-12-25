# Calidad de los datos

Los precios de «¿A cómo?» salen de la base del Programa Mundial de Alimentos (PMA), que junta datos
oficiales de Bolivia. Es la mejor serie abierta que hay, pero trae errores que parecen de carga: precios
por arroba anotados como «kilo», filas que repiten las de otra ciudad y un mes entero que aparece dos
veces. Este documento cuenta qué se encontró y qué se hizo con cada dato.

Nunca se inventa un precio. Un dato dudoso no se muestra, y su valor original se guarda.

## En cifras

| | Todos | De tienda | Mayoristas |
|---|---:|---:|---:|
| Leídos | 24.959 | 19.625 | 5.334 |
| Correctos como venían | 20.192 | 14.859 | 5.333 |
| Convertidos (la etiqueta de unidad estaba mal) | 2.621 | 2.621 | 0 |
| Apartados | 2.146 | 2.145 | 1 |
| **Publicables** | **22.813** | **17.480** | **5.333** |

Algunos publicables son el mismo precio con dos etiquetas de unidad en la misma ciudad. Contados una sola
vez por producto, ciudad y mes son 22.269. Los mayoristas de esta base se guardan pero no se publican: para
eso está el SIIP, que sigue al día.

Por qué se apartaron los 2.146:

| Motivo | Datos | Qué quiere decir |
|---|---:|---|
| `cambio_de_definicion` | 919 | La serie parece pasar a otro corte o a otra variedad. Son precios que pueden ser buenos, pero unirlos con los de después mostraría un alza que no existió. |
| `unidad_no_comprobada` | 345 | No se sabe por qué cantidad es el precio. |
| `copia_de_otra_serie` | 346 | Trae el número de otra ciudad o de otro producto. |
| `otro_nombre_mismo_dato` | 209 | El mismo precio ya está publicado con el nombre que le corresponde. |
| `mezcla_de_productos` | 183 | Parece el promedio de dos cosas distintas. |
| `mes_repetido` | 88 | Diciembre de 2025 es idéntico a noviembre en los 88 precios. |
| `dos_precios_para_lo_mismo` | 50 | La ciudad tiene dos precios distintos para lo mismo; queda el que mejor encaja. |
| `salto_sin_explicacion` | 6 | Un precio suelto que se dispara y vuelve, sin que otra ciudad se mueva. |

## ¿Acierta? La comprobación con la fuente original

El INE levanta casi todos estos precios y declara la unidad de cada uno; la FAO los publica con esa unidad.
En 12.393 datos el número de la base del PMA es idéntico al de alguna de las dos, así que se sabe que es el
mismo precio y se puede comparar la unidad (`datos/unidades_oficiales.csv`, `calidad/oficial.py`).

| | Datos | Unidad correcta |
|---|---:|---:|
| La base tal como viene | 12.393 | 10.573 (85,3%) |
| Lo publicado, antes de mirar la unidad oficial | 11.531 | 11.427 (99,1%) |
| Lo publicado hoy | 11.805 | 11.805 (100%) |

La fila del medio es la que mide el método: las decisiones se tomaron sin conocer la respuesta. Falló en una
sola serie, el fideo de Potosí: se tomó por kilo y es por media cuartilla (1,4375 kg). El control con el
mayorista no lo avisó porque 1,6 veces el precio mayorista era creíble; corregido queda en 1,1.

Con la unidad oficial también se recuperaron tres series que estaban apartadas por duda: la papa imilla de
Santa Cruz (3 libras), el fideo de Cobija (400 gramos) y la leche de Oruro desde julio de 2022 (2 litros).
La sospecha escrita en cada caso resultó ser la correcta.

La última fila da 100% porque ahora esas unidades son parte de las reglas: ya no mide nada, pero una prueba
la vigila. Los datos que no coinciden con ninguna de las dos fuentes no se pueden comprobar así.

## Qué se encontró

**Unidades cambiadas (2.621 datos en 31 series).** En Cochabamba el «kilo» de papa figura a 42 Bs en enero
de 2018. Es el precio de la arroba, que trae 11,5 kilos: la misma fuente tiene otra serie rotulada
«11.5 KG» con el mismo número. En otros casos el cambio llega a mitad de la serie: en julio de 2022 la
harina de Sucre pasa de 6,14 a 18,06 (desde ahí es por cuartilla) y la de La Paz baja de 6,85 a 3,20
(desde ahí es por libra), mientras Cochabamba sigue igual.

**Filas mezcladas (346 datos).** El fideo de La Paz trae el precio del pollo de Sucre en 61 meses. El azúcar
y la leche de Cobija repiten los de Sucre en 91 y 89 meses, y el arroz de buena calidad de Cochabamba
repite el arroz grano largo de Sucre en 91. Todo eso termina en julio de 2025: desde agosto cada serie
vuelve a tener números propios.

**Promedios de cosas distintas (183 datos).** La papa de Cobija salta entre 7 y 24 Bs. En los 61 meses altos
parece el promedio entre el kilo de Cobija y la arroba de Sucre: al deshacer la cuenta queda un kilo de
entre 6,3 y 9,4 Bs, parejo y creíble. Lo mismo parece pasar con el huevo de Cobija y con el de Trinidad.

**Dos cortes de carne (cinco ciudades).** En Cobija, Potosí, Santa Cruz, Tarija y Trinidad la carne de res
alterna entre dos niveles de 2018 a 2020 y en junio de 2021 se queda en el más alto (Potosí pasa de 29,54
a 40,00). El precio mayorista de esos meses no se movió. Por eso allí la serie se publica desde junio de
2021.

**Nombres que cambian en enero de 2018.** Desde ese mes el arroz «estaquilla» deja de serlo en siete
ciudades y repite la variedad principal de cada una. El grano largo de Sucre y de Trinidad sube 17% y 21%
de golpe, y la carne de Cochabamba 17%. Parecen cambios de variedad o de corte; esas series se publican
desde 2018.

## Cómo se decidió

Cuatro reglas, siempre en este orden:

1. **Mes repetido.** Si al menos 9 de cada 10 precios de un mes son idénticos a los del mes anterior, se
   aparta el mes entero.
2. **Copia.** Si dos ciudades traen el mismo número en 20 meses o más, sin contar los redondos y con al
   menos 5 precios distintos, una es copia. Queda la que se registra desde antes.
3. **Decisiones escritas.** Las unidades, y las series que hubo que apartar una por una, están en
   `datos/reglas_unidad.json`. Cada decisión lleva su evidencia en una frase.
4. **Salto suelto.** Si un precio queda una vez y media por encima o por debajo de los meses de antes y de
   los de después, y ninguna otra ciudad se movió, se aparta. En la punta de la serie, donde solo hay un
   lado para comparar, se exige el doble. Si meses después el precio se mantiene, vuelve solo.

La última regla cuida las alzas de verdad. La carne sube en las nueve ciudades entre 2024 y 2025 y se
publica completa, salvo el diciembre repetido. El pollo de La Paz a 32 Bs en junio de 2026 también, porque Oruro subió ese mismo mes.
El pan estuvo años a 0,50 y luego subió: como el alza se quedó, no se toca.

## La comprobación con los precios al por mayor

El SIIP, del Ministerio de Producción, publica precios mayoristas desde 2019 con unidades claras. Un precio
de tienda tiene que ser algo mayor que el mayorista. Si sale la mitad o el triple, la unidad está mal.

La tabla divide el precio de tienda ya limpio entre el mayorista, por kilo, con la mediana de cada año. El
guion indica que faltan datos. Con las etiquetas originales, la papa «por kilo» de La Paz daba 14 veces el
mayorista; corregida da entre 1,0 y 1,4.

| Producto | Ciudad | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Pollo | Cobija | 1,11 | – | 1,13 | 1,15 | 1,19 | – | – | – |
| Pollo | Cochabamba | 1,15 | 1,02 | 1,04 | 1,09 | 1,08 | 1,09 | 1,02 | – |
| Pollo | La Paz | 1,13 | 1,06 | 1,09 | 1,11 | 1,10 | 1,12 | 1,09 | 0,98 |
| Pollo | Oruro | 1,18 | 1,12 | 1,03 | 1,14 | 1,12 | 1,13 | 1,03 | – |
| Pollo | Potosí | 1,15 | 1,11 | 1,09 | 1,13 | 1,14 | 1,13 | 1,02 | – |
| Pollo | Santa Cruz | 1,14 | 1,15 | 1,10 | 1,12 | 1,11 | 1,10 | 1,09 | 1,20 |
| Pollo | Sucre | 1,29 | 1,25 | 1,17 | 1,20 | 1,18 | 1,22 | 1,08 | – |
| Pollo | Tarija | 1,06 | 1,11 | 1,08 | 1,04 | 1,12 | 1,11 | 1,10 | – |
| Pollo | Trinidad | 1,02 | – | 1,05 | 1,05 | 1,04 | 1,21 | – | – |
| Carne de res | Cobija | – | – | 1,42 | 1,46 | 1,54 | – | – | – |
| Carne de res | Cochabamba | 1,39 | 1,39 | 1,28 | 1,25 | 1,27 | 1,27 | 1,22 | – |
| Carne de res | La Paz | 1,34 | 1,36 | 1,36 | 1,28 | 1,31 | 1,30 | – | 1,39 |
| Carne de res | Oruro | 1,17 | 1,20 | 1,27 | 1,18 | 1,24 | 1,26 | 1,20 | – |
| Carne de res | Potosí | – | – | 1,81 | 1,68 | 1,76 | 1,78 | 1,61 | – |
| Carne de res | Santa Cruz | – | – | 1,48 | 1,60 | 1,42 | 1,36 | 1,25 | 1,52 |
| Carne de res | Sucre | 1,27 | 1,38 | 1,27 | 1,25 | 1,28 | 1,24 | 1,18 | – |
| Carne de res | Tarija | – | – | 1,76 | 1,78 | 2,01 | 1,94 | 1,55 | – |
| Carne de res | Trinidad | – | – | 1,67 | 1,67 | 1,64 | 1,65 | – | – |
| Arroz | Cochabamba | 1,14 | 1,12 | 1,13 | 1,17 | 1,15 | 0,97 | 1,01 | – |
| Arroz | La Paz | 1,07 | 1,08 | 1,14 | 1,16 | 1,20 | 1,19 | 1,03 | 1,10 |
| Arroz | Oruro | 1,45 | 1,37 | 1,32 | 1,40 | 1,40 | 1,23 | 1,19 | – |
| Arroz | Potosí | 1,42 | 1,47 | 1,45 | 1,39 | 1,37 | 1,12 | 1,22 | – |
| Arroz | Santa Cruz | 1,10 | 1,05 | 1,16 | 1,17 | 1,19 | 1,22 | 1,07 | 1,19 |
| Arroz | Sucre | 1,61 | 1,58 | 1,56 | 1,53 | 1,44 | 1,54 | 1,24 | – |
| Arroz | Tarija | 0,85 | 1,30 | 0,96 | 0,88 | 0,88 | 1,05 | 1,02 | – |
| Arroz | Trinidad | 1,56 | – | 1,45 | 1,53 | 1,48 | 1,54 | – | – |
| Azúcar | Cochabamba | 1,58 | 1,58 | 1,70 | – | – | – | – | – |
| Azúcar | La Paz | 1,57 | 1,59 | 1,67 | 1,33 | 1,25 | 1,22 | 1,32 | 1,39 |
| Azúcar | Oruro | 1,45 | 1,45 | 1,52 | – | – | – | – | – |
| Azúcar | Potosí | 1,79 | 1,83 | 1,97 | – | – | – | – | – |
| Azúcar | Santa Cruz | 1,47 | 1,56 | 1,66 | 1,30 | 1,21 | 1,19 | 1,25 | 1,31 |
| Azúcar | Sucre | 1,69 | 1,77 | 1,82 | 1,50 | 1,28 | 1,26 | 1,36 | – |
| Azúcar | Tarija | 1,60 | 1,55 | 1,72 | – | – | – | – | – |
| Azúcar | Trinidad | 1,11 | – | 1,24 | – | – | – | – | – |
| Fideo | Cobija | 1,60 | – | – | 1,53 | 1,42 | – | – | – |
| Fideo | Cochabamba | 1,43 | 1,40 | 1,39 | 1,28 | 1,12 | 1,17 | 1,21 | – |
| Fideo | La Paz | 1,32 | 1,34 | 1,34 | – | – | – | 1,23 | 1,27 |
| Fideo | Oruro | 1,18 | 1,19 | 1,19 | 1,13 | 1,16 | 1,16 | 1,24 | – |
| Fideo | Potosí | 1,16 | 1,15 | 1,15 | 1,06 | 1,02 | 1,04 | 1,09 | – |
| Fideo | Santa Cruz | 1,26 | 1,18 | 1,32 | 1,24 | 1,22 | 1,19 | 1,23 | 1,17 |
| Fideo | Sucre | 1,32 | 1,31 | 1,14 | 1,15 | 1,15 | 1,20 | 1,14 | – |
| Fideo | Tarija | 1,50 | 1,49 | 1,30 | 1,19 | 1,20 | 1,23 | 1,25 | – |
| Fideo | Trinidad | 1,53 | – | 2,09 | 1,27 | 1,21 | 1,18 | – | – |
| Harina | Cochabamba | 1,56 | 1,56 | 1,43 | 1,39 | 1,36 | 1,44 | – | – |
| Harina | La Paz | 1,52 | 1,55 | 1,56 | 1,33 | 1,26 | 1,39 | 1,29 | 1,30 |
| Harina | Oruro | – | – | – | – | – | – | 1,10 | – |
| Harina | Santa Cruz | 1,28 | 1,36 | 1,26 | 1,25 | 1,20 | 1,25 | 1,23 | 1,28 |
| Harina | Sucre | – | – | – | 1,15 | 1,11 | 1,22 | – | – |
| Harina | Trinidad | 1,09 | – | 1,21 | 1,19 | 1,15 | 1,24 | – | – |
| Papa imilla | Cobija | 1,16 | – | 1,35 | – | – | – | – | – |
| Papa imilla | Cochabamba | 1,15 | 1,25 | 1,40 | 1,21 | 1,39 | 1,44 | 1,44 | – |
| Papa imilla | La Paz | 1,22 | 1,28 | 1,39 | 1,25 | 1,19 | 1,24 | 1,19 | 1,03 |
| Papa imilla | Oruro | 1,18 | 1,24 | 1,27 | 1,13 | 1,13 | 1,27 | 1,22 | – |
| Papa imilla | Potosí | 1,18 | 1,05 | 1,29 | 1,09 | 1,16 | 0,97 | 1,29 | – |
| Papa imilla | Santa Cruz | 1,77 | 1,69 | 1,56 | 1,38 | 1,47 | 1,51 | 1,49 | 1,34 |
| Papa imilla | Sucre | 1,22 | 1,21 | 1,22 | 1,22 | 1,07 | 1,22 | 1,29 | – |
| Papa imilla | Trinidad | 1,53 | – | 1,61 | 1,34 | 1,24 | 1,05 | – | – |
| Huevo | Cobija | 1,19 | – | – | – | – | – | – | – |
| Huevo | Cochabamba | 1,00 | 1,00 | 0,92 | 1,03 | 1,05 | 0,99 | 1,01 | – |
| Huevo | La Paz | 1,03 | 0,93 | 1,11 | 1,04 | 1,03 | 0,98 | 1,01 | – |
| Huevo | Oruro | 1,17 | 1,21 | 1,21 | 1,08 | 1,13 | 1,09 | 0,95 | – |
| Huevo | Potosí | 1,17 | 1,22 | 1,27 | 1,19 | 1,14 | 1,09 | 1,06 | – |
| Huevo | Santa Cruz | 1,03 | 1,01 | 1,03 | 1,06 | 1,04 | 1,02 | 1,12 | – |
| Huevo | Sucre | 0,97 | 1,10 | 0,94 | 1,10 | 1,12 | 1,06 | 1,02 | – |
| Huevo | Tarija | 1,12 | 1,23 | 0,96 | 0,96 | 1,08 | 0,99 | 1,08 | – |
| Huevo | Trinidad | 1,42 | – | 1,22 | – | – | – | – | – |
| Leche | Cochabamba | 0,71 | 0,68 | 0,68 | 0,70 | 0,70 | 0,72 | 0,82 | – |
| Leche | Oruro | 0,84 | 0,84 | 0,83 | 0,81 | 0,82 | 0,82 | 0,72 | – |
| Leche | Santa Cruz | 0,83 | 0,83 | 0,86 | 0,83 | 0,84 | 0,83 | 0,93 | – |
| Leche | Sucre | 0,86 | 0,81 | 0,84 | 0,88 | 0,84 | 0,84 | – | – |
| Leche | Tarija | 0,95 | 1,05 | 0,89 | 0,89 | 1,00 | 0,97 | 0,84 | – |
| Leche | Trinidad | 0,80 | – | 0,73 | 0,74 | 0,76 | 0,76 | – | – |
| Maíz | La Paz | 1,54 | 1,33 | 1,29 | 1,21 | 1,47 | 1,63 | 1,31 | 1,11 |
| Maíz | Oruro | 3,07 | 2,29 | 1,74 | 1,61 | 1,80 | 2,19 | 1,53 | – |

Lo esperable es que esté entre 0,95 y 2,2. Quedan fuera:

- **Leche, todas las ciudades (0,68 a 1,05).** No es un error: el PMA sigue la leche cruda y el SIIP la
  envasada, que es más cara.
- **Huevo de Cochabamba en 2021, La Paz en 2020 y Sucre en 2021 (0,92 a 0,94).** El SIIP sigue solo el
  huevo grande.
- **Arroz de Tarija en 2019, 2022 y 2023 (0,85 a 0,88).** El grano largo de Tarija es más barato que el
  arroz «de primera» del SIIP.
- **Maíz de Oruro en 2019 y 2020 (3,07 y 2,29).** Ver las dudas.

El SIIP también tiene errores sueltos y no entra en el cálculo: solo sirvió para comprobar. Antes de 2019
no hay con qué comparar, y se decidió por la continuidad de cada serie y por las otras ciudades.

## Qué queda en duda

- **Papa holandesa de Santa Cruz.** Tiene el mismo salto de tres veces que tenía la imilla, pero ninguna
  fuente la declara aparte. No se publica.
- **Pan de Tarija.** Va por escalones de 0,50, 1,00 y 5,00 que nadie más acompaña, y la FAO lo trae parejo a
  1,00. No se publica nada.
- **Maíz.** Solo hay dos ciudades. El de La Paz se convirtió de libra a kilo porque así cuadra con el
  mayorista, pero no hay otra serie de tienda que lo confirme. El de Oruro no cuadra bien de ninguna forma.
- **Papa de Tarija.** Por cuartilla queda 20% por debajo del mayorista. Hay solo 12 meses para comparar, y
  la serie rotulada «Cuartilla» trae el mismo número, así que se dejó.
- **Junio y julio de 2021.** Muchos precios de harina, arroz y leche vienen redondeados a bolivianos
  enteros (18 de 26). La diferencia es de hasta unos 50 centavos y se publican.
- **Copias de número redondo.** De 2018 a mediados de 2020 la leche de Cobija y la de Sucre están las dos a
  5,00. Se apartan por ser parte de la misma copia, pero ese tramo solo no alcanza para probarlo.
- **Qué mes es el repetido.** Se apartó diciembre de 2025 porque es el segundo; no se puede saber si el
  dato propio era el de noviembre.

## Serie por serie

Los nombres son los de la fuente. Las cuentas se rehacen con `python -m calidad.informe`.

| Serie de la fuente | Leídos | Convertidos | Apartados | Publicados | Tramo publicado | Por qué se apartó |
|---|---:|---:|---:|---:|---|---|
| Bread (wheat) · KG · Retail · Potosi | 73 | 73 | 0 | 73 | 2009-02 a 2020-03 |  |
| Bread (wheat) · Unit · Retail · Cobija | 153 | 0 | 1 | 152 | 2010-01 a 2026-10 | mes_repetido (1) |
| Bread (wheat) · Unit · Retail · Cochabamba City | 212 | 0 | 2 | 210 | 2009-01 a 2026-10 | copia_de_otra_serie (1), mes_repetido (1) |
| Bread (wheat) · Unit · Retail · La Paz City | 211 | 0 | 1 | 210 | 2009-02 a 2026-10 | mes_repetido (1) |
| Bread (wheat) · Unit · Retail · Oruro City | 147 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Bread (wheat) · Unit · Retail · Potosi | 153 | 0 | 1 | 152 | 2010-01 a 2026-10 | mes_repetido (1) |
| Bread (wheat) · Unit · Retail · Santa Cruz City | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Bread (wheat) · Unit · Retail · Sucre | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Bread (wheat) · Unit · Retail · Tarija City | 212 | 0 | 212 | 0 | nada | unidad_no_comprobada (211), mes_repetido (1) |
| Bread (wheat) · Unit · Retail · Trinidad | 212 | 0 | 2 | 210 | 2009-01 a 2026-10 | salto_sin_explicacion (1), mes_repetido (1) |
| Eggs · Unit · Retail · Cobija | 136 | 0 | 62 | 74 | 2015-04 a 2026-10 | mezcla_de_productos (61), mes_repetido (1) |
| Eggs · Unit · Retail · Cochabamba City | 136 | 0 | 1 | 135 | 2015-04 a 2026-10 | mes_repetido (1) |
| Eggs · Unit · Retail · La Paz City | 136 | 0 | 1 | 135 | 2015-04 a 2026-10 | mes_repetido (1) |
| Eggs · Unit · Retail · Oruro City | 136 | 0 | 1 | 135 | 2015-04 a 2026-10 | mes_repetido (1) |
| Eggs · Unit · Retail · Potosi | 136 | 0 | 1 | 135 | 2015-04 a 2026-10 | mes_repetido (1) |
| Eggs · Unit · Retail · Santa Cruz City | 136 | 0 | 1 | 135 | 2015-04 a 2026-10 | mes_repetido (1) |
| Eggs · Unit · Retail · Sucre | 136 | 0 | 1 | 135 | 2015-04 a 2026-10 | mes_repetido (1) |
| Eggs · Unit · Retail · Tarija City | 136 | 0 | 1 | 135 | 2015-04 a 2026-10 | mes_repetido (1) |
| Eggs · Unit · Retail · Trinidad | 132 | 0 | 62 | 70 | 2015-07 a 2026-10 | mezcla_de_productos (61), mes_repetido (1) |
| Maize (yellow) · 46 KG · Wholesale · Cochabamba City | 164 | 0 | 1 | 163 | 2008-06 a 2022-06 | salto_sin_explicacion (1) |
| Maize (yellow) · 46 KG · Wholesale · La Paz City | 165 | 0 | 0 | 165 | 2008-06 a 2022-06 |  |
| Maize (yellow) · 46 KG · Wholesale · Oruro City | 146 | 0 | 0 | 146 | 2008-07 a 2022-06 |  |
| Maize (yellow) · 46 KG · Wholesale · Santa Cruz City | 163 | 0 | 0 | 163 | 2008-06 a 2022-06 |  |
| Maize (yellow) · 46 KG · Wholesale · Trinidad | 132 | 0 | 0 | 132 | 2010-04 a 2022-06 |  |
| Maize (yellow) · Pound · Retail · La Paz City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Maize (yellow) · Pound · Retail · Oruro City | 106 | 0 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Meat (beef, chops with bones) · KG · Retail · Cobija | 190 | 0 | 126 | 64 | 2021-06 a 2026-10 | cambio_de_definicion (125), mes_repetido (1) |
| Meat (beef, chops with bones) · KG · Retail · Cochabamba City | 190 | 0 | 86 | 104 | 2018-01 a 2026-10 | cambio_de_definicion (84), salto_sin_explicacion (1), mes_repetido (1) |
| Meat (beef, chops with bones) · KG · Retail · La Paz City | 190 | 0 | 1 | 189 | 2010-01 a 2026-10 | mes_repetido (1) |
| Meat (beef, chops with bones) · KG · Retail · Oruro City | 190 | 0 | 1 | 189 | 2010-01 a 2026-10 | mes_repetido (1) |
| Meat (beef, chops with bones) · KG · Retail · Potosi | 190 | 0 | 126 | 64 | 2021-06 a 2026-10 | cambio_de_definicion (125), mes_repetido (1) |
| Meat (beef, chops with bones) · KG · Retail · Santa Cruz City | 190 | 0 | 126 | 64 | 2021-06 a 2026-10 | cambio_de_definicion (125), mes_repetido (1) |
| Meat (beef, chops with bones) · KG · Retail · Sucre | 189 | 0 | 1 | 188 | 2010-01 a 2026-10 | mes_repetido (1) |
| Meat (beef, chops with bones) · KG · Retail · Tarija City | 190 | 0 | 126 | 64 | 2021-06 a 2026-10 | cambio_de_definicion (125), mes_repetido (1) |
| Meat (beef, chops with bones) · KG · Retail · Trinidad | 188 | 0 | 124 | 64 | 2021-06 a 2026-10 | cambio_de_definicion (123), mes_repetido (1) |
| Meat (chicken, whole) · 46 KG · Wholesale · Cochabamba City | 144 | 0 | 0 | 144 | 2008-03 a 2020-02 |  |
| Meat (chicken, whole) · 46 KG · Wholesale · La Paz City | 146 | 0 | 0 | 146 | 2008-01 a 2020-02 |  |
| Meat (chicken, whole) · 46 KG · Wholesale · Oruro City | 140 | 0 | 0 | 140 | 2008-07 a 2020-02 |  |
| Meat (chicken, whole) · 46 KG · Wholesale · Santa Cruz City | 141 | 0 | 0 | 141 | 2008-04 a 2020-02 |  |
| Meat (chicken, whole) · 46 KG · Wholesale · Trinidad | 116 | 0 | 0 | 116 | 2010-04 a 2020-01 |  |
| Meat (chicken, whole) · KG · Retail · Cobija | 190 | 0 | 1 | 189 | 2010-01 a 2026-10 | mes_repetido (1) |
| Meat (chicken, whole) · KG · Retail · Cochabamba City | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Meat (chicken, whole) · KG · Retail · La Paz City | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Meat (chicken, whole) · KG · Retail · Oruro City | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Meat (chicken, whole) · KG · Retail · Potosi | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Meat (chicken, whole) · KG · Retail · Santa Cruz City | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Meat (chicken, whole) · KG · Retail · Sucre | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Meat (chicken, whole) · KG · Retail · Tarija City | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Meat (chicken, whole) · KG · Retail · Trinidad | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Milk (non-pasteurized) · L · Retail · Cobija | 106 | 0 | 92 | 14 | 2025-08 a 2026-10 | copia_de_otra_serie (91), mes_repetido (1) |
| Milk (non-pasteurized) · L · Retail · Cochabamba City | 214 | 0 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Milk (non-pasteurized) · L · Retail · La Paz City | 108 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Milk (non-pasteurized) · L · Retail · Oruro City | 214 | 51 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Milk (non-pasteurized) · L · Retail · Potosi | 108 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Milk (non-pasteurized) · L · Retail · Santa Cruz City | 214 | 0 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Milk (non-pasteurized) · L · Retail · Sucre | 214 | 0 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Milk (non-pasteurized) · L · Retail · Tarija City | 214 | 0 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Milk (non-pasteurized) · L · Retail · Trinidad | 214 | 0 | 2 | 212 | 2009-01 a 2026-10 | salto_sin_explicacion (1), mes_repetido (1) |
| Noodles (short) · KG · Retail · Cobija | 113 | 0 | 0 | 113 | 2010-01 a 2021-05 |  |
| Noodles (short) · KG · Retail · Oruro City | 114 | 0 | 0 | 114 | 2010-01 a 2021-05 |  |
| Noodles (short) · KG · Retail · Santa Cruz City | 114 | 0 | 0 | 114 | 2010-01 a 2021-05 |  |
| Noodles (short) · KG · Retail · Sucre | 112 | 0 | 0 | 112 | 2010-01 a 2021-05 |  |
| Noodles (short) · KG · Retail · Tarija City | 114 | 0 | 0 | 114 | 2010-01 a 2021-05 |  |
| Noodles (short) · KG · Retail · Trinidad | 110 | 0 | 0 | 110 | 2010-01 a 2021-05 |  |
| Noodles (short) · Pound · Retail · Cobija | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Noodles (short) · Pound · Retail · Cochabamba City | 190 | 0 | 1 | 189 | 2010-01 a 2026-10 | mes_repetido (1) |
| Noodles (short) · Pound · Retail · La Paz City | 190 | 0 | 62 | 128 | 2010-01 a 2026-10 | copia_de_otra_serie (60), salto_sin_explicacion (1), mes_repetido (1) |
| Noodles (short) · Pound · Retail · Oruro City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Noodles (short) · Pound · Retail · Potosi | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Noodles (short) · Pound · Retail · Santa Cruz City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Noodles (short) · Pound · Retail · Sucre | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Noodles (short) · Pound · Retail · Tarija City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Noodles (short) · Pound · Retail · Trinidad | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Dutch) · 11.5 KG · Retail · Cochabamba City | 29 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · 11.5 KG · Retail · La Paz City | 29 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · 11.5 KG · Retail · Potosi | 29 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · 11.5 KG · Retail · Sucre | 29 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · Cuartilla · Retail · Oruro City | 29 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · Cuartilla · Retail · Tarija City | 29 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · KG · Retail · Cochabamba City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Dutch) · KG · Retail · Potosi | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Dutch) · KG · Retail · Santa Cruz City | 106 | 0 | 106 | 0 | nada | unidad_no_comprobada (105), mes_repetido (1) |
| Potatoes (Dutch) · KG · Retail · Tarija City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Dutch) · Pound · Retail · Santa Cruz City | 29 | 0 | 29 | 0 | nada | unidad_no_comprobada (29) |
| Potatoes (Irish, imilla) · 11.5 KG · Retail · Cochabamba City | 136 | 0 | 1 | 135 | 2009-01 a 2021-05 | salto_sin_explicacion (1) |
| Potatoes (Irish, imilla) · 11.5 KG · Retail · La Paz City | 147 | 0 | 3 | 144 | 2009-01 a 2021-05 | dos_precios_para_lo_mismo (3) |
| Potatoes (Irish, imilla) · 11.5 KG · Retail · Potosi | 147 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Potatoes (Irish, imilla) · 11.5 KG · Retail · Sucre | 147 | 0 | 2 | 145 | 2009-01 a 2021-05 | dos_precios_para_lo_mismo (2) |
| Potatoes (Irish, imilla) · 46 KG · Wholesale · Cochabamba City | 146 | 0 | 0 | 146 | 2008-01 a 2020-02 |  |
| Potatoes (Irish, imilla) · 46 KG · Wholesale · La Paz City | 146 | 0 | 0 | 146 | 2008-01 a 2020-02 |  |
| Potatoes (Irish, imilla) · 46 KG · Wholesale · Oruro City | 140 | 0 | 0 | 140 | 2008-07 a 2020-02 |  |
| Potatoes (Irish, imilla) · 46 KG · Wholesale · Santa Cruz City | 141 | 0 | 0 | 141 | 2008-05 a 2020-02 |  |
| Potatoes (Irish, imilla) · 46 KG · Wholesale · Trinidad | 117 | 0 | 0 | 117 | 2010-04 a 2020-01 |  |
| Potatoes (Irish, imilla) · Cuartilla · Retail · Oruro City | 85 | 0 | 4 | 81 | 2012-06 a 2021-05 | dos_precios_para_lo_mismo (4) |
| Potatoes (Irish, imilla) · Cuartilla · Retail · Tarija City | 85 | 0 | 0 | 85 | 2012-06 a 2021-05 |  |
| Potatoes (Irish, imilla) · KG · Retail · Cobija | 190 | 0 | 62 | 128 | 2010-01 a 2026-10 | mezcla_de_productos (61), mes_repetido (1) |
| Potatoes (Irish, imilla) · KG · Retail · Cochabamba City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Irish, imilla) · KG · Retail · La Paz City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Irish, imilla) · KG · Retail · Oruro City | 214 | 78 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Irish, imilla) · KG · Retail · Potosi | 106 | 64 | 42 | 64 | 2021-06 a 2026-10 | dos_precios_para_lo_mismo (41), mes_repetido (1) |
| Potatoes (Irish, imilla) · KG · Retail · Santa Cruz City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Irish, imilla) · KG · Retail · Sucre | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Irish, imilla) · KG · Retail · Tarija City | 157 | 90 | 1 | 156 | 2009-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Irish, imilla) · KG · Retail · Trinidad | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Potatoes (Irish, imilla) · Libra · Retail · Santa Cruz City | 66 | 0 | 0 | 66 | 2009-01 a 2020-03 |  |
| Potatoes (Irish, imilla) · Pound · Retail · Santa Cruz City | 85 | 38 | 0 | 85 | 2012-06 a 2021-05 |  |
| Potatoes (black) · KG · Retail · Trinidad | 29 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Quinoa · 46 KG · Wholesale · Cochabamba City | 140 | 0 | 0 | 140 | 2010-07 a 2022-06 |  |
| Quinoa · 46 KG · Wholesale · La Paz City | 109 | 0 | 0 | 109 | 2010-07 a 2022-06 |  |
| Quinoa · 46 KG · Wholesale · Trinidad | 63 | 0 | 0 | 63 | 2010-09 a 2017-01 |  |
| Rice (Grano de Oro) · KG · Retail · Cochabamba City | 108 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Rice (Grano de Oro) · KG · Retail · La Paz City | 214 | 51 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Rice (Grano de Oro) · KG · Retail · Oruro City | 162 | 0 | 0 | 162 | 2009-01 a 2022-06 |  |
| Rice (Grano de Oro) · KG · Retail · Potosi | 214 | 51 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Rice (carolina 2da) · KG · Retail · Cochabamba City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Rice (carolina 2da) · KG · Retail · La Paz City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Rice (carolina 2da) · KG · Retail · Santa Cruz City | 212 | 0 | 13 | 199 | 2009-01 a 2026-10 | copia_de_otra_serie (12), mes_repetido (1) |
| Rice (carolina 2da) · KG · Retail · Trinidad | 6 | 0 | 0 | 6 | 2018-01 a 2018-06 |  |
| Rice (carolina, 1st) · KG · Retail · Santa Cruz City | 214 | 0 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Rice (estaquilla) · Cuartilla · Retail · Cochabamba City | 59 | 0 | 0 | 59 | 2010-01 a 2021-05 |  |
| Rice (estaquilla) · Cuartilla · Retail · Potosi | 114 | 0 | 30 | 84 | 2010-01 a 2017-12 | otro_nombre_mismo_dato (30) |
| Rice (estaquilla) · KG · Retail · Cobija | 30 | 0 | 0 | 30 | 2018-01 a 2021-05 |  |
| Rice (estaquilla) · KG · Retail · Cochabamba City | 79 | 0 | 0 | 79 | 2009-01 a 2017-12 |  |
| Rice (estaquilla) · KG · Retail · La Paz City | 22 | 0 | 0 | 22 | 2009-01 a 2016-11 |  |
| Rice (estaquilla) · KG · Retail · Oruro City | 138 | 0 | 30 | 108 | 2009-01 a 2017-12 | otro_nombre_mismo_dato (30) |
| Rice (estaquilla) · KG · Retail · Potosi | 22 | 0 | 0 | 22 | 2009-01 a 2016-11 |  |
| Rice (estaquilla) · KG · Retail · Santa Cruz City | 30 | 0 | 30 | 0 | nada | otro_nombre_mismo_dato (30) |
| Rice (estaquilla) · KG · Retail · Sucre | 137 | 0 | 29 | 108 | 2009-01 a 2017-12 | otro_nombre_mismo_dato (29) |
| Rice (estaquilla) · KG · Retail · Tarija City | 30 | 0 | 30 | 0 | nada | otro_nombre_mismo_dato (30) |
| Rice (estaquilla) · KG · Retail · Trinidad | 30 | 0 | 30 | 0 | nada | otro_nombre_mismo_dato (30) |
| Rice (estaquilla) · Pound · Retail · La Paz City | 114 | 0 | 30 | 84 | 2010-01 a 2017-12 | otro_nombre_mismo_dato (30) |
| Rice (good quality) · Cuartilla · Retail · Cochabamba City | 55 | 0 | 0 | 55 | 2012-06 a 2017-12 |  |
| Rice (good quality) · KG · Retail · Cochabamba City | 106 | 14 | 92 | 14 | 2025-08 a 2026-10 | copia_de_otra_serie (91), mes_repetido (1) |
| Rice (good quality) · KG · Retail · Oruro City | 161 | 0 | 1 | 160 | 2012-06 a 2026-10 | mes_repetido (1) |
| Rice (high quality) · 46 KG · Wholesale · Cochabamba City | 7 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (high quality) · 46 KG · Wholesale · La Paz City | 7 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (high quality) · 46 KG · Wholesale · Oruro City | 7 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (high quality) · 46 KG · Wholesale · Santa Cruz City | 7 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (high quality) · 46 KG · Wholesale · Trinidad | 7 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (long grain) · KG · Retail · Sucre | 212 | 0 | 107 | 105 | 2018-01 a 2026-10 | cambio_de_definicion (106), mes_repetido (1) |
| Rice (long grain) · KG · Retail · Tarija City | 212 | 0 | 1 | 211 | 2009-01 a 2026-10 | mes_repetido (1) |
| Rice (long grain) · KG · Retail · Trinidad | 212 | 0 | 107 | 105 | 2018-01 a 2026-10 | cambio_de_definicion (106), mes_repetido (1) |
| Rice (medium grain) · KG · Retail · Cobija | 84 | 0 | 0 | 84 | 2010-01 a 2017-12 |  |
| Rice (medium grain) · KG · Retail · Trinidad | 135 | 0 | 1 | 134 | 2010-01 a 2026-10 | mes_repetido (1) |
| Rice (medium quality) · 46 KG · Wholesale · Cochabamba City | 7 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (medium quality) · 46 KG · Wholesale · La Paz City | 7 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (medium quality) · 46 KG · Wholesale · Oruro City | 7 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (medium quality) · 46 KG · Wholesale · Santa Cruz City | 7 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (medium quality) · 46 KG · Wholesale · Trinidad | 7 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (ordinary, first quality) · 46 KG · Wholesale · Cochabamba City | 133 | 0 | 0 | 133 | 2010-07 a 2021-10 |  |
| Rice (ordinary, first quality) · 46 KG · Wholesale · La Paz City | 133 | 0 | 0 | 133 | 2010-07 a 2021-10 |  |
| Rice (ordinary, first quality) · 46 KG · Wholesale · Oruro City | 133 | 0 | 0 | 133 | 2010-07 a 2021-10 |  |
| Rice (ordinary, first quality) · 46 KG · Wholesale · Santa Cruz City | 132 | 0 | 0 | 132 | 2010-07 a 2021-10 |  |
| Rice (ordinary, first quality) · 46 KG · Wholesale · Trinidad | 110 | 0 | 0 | 110 | 2011-01 a 2021-10 |  |
| Rice (ordinary, second quality) · 46 KG · Wholesale · Cochabamba City | 163 | 0 | 0 | 163 | 2008-01 a 2021-10 |  |
| Rice (ordinary, second quality) · 46 KG · Wholesale · La Paz City | 163 | 0 | 0 | 163 | 2008-01 a 2021-10 |  |
| Rice (ordinary, second quality) · 46 KG · Wholesale · Oruro City | 157 | 0 | 0 | 157 | 2008-07 a 2021-10 |  |
| Rice (ordinary, second quality) · 46 KG · Wholesale · Santa Cruz City | 159 | 0 | 0 | 159 | 2008-04 a 2021-10 |  |
| Rice (ordinary, second quality) · 46 KG · Wholesale · Trinidad | 95 | 0 | 0 | 95 | 2010-04 a 2021-10 |  |
| Rice (white) · KG · Retail · Tarija City | 108 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Sugar · KG · Retail · Cobija | 60 | 0 | 0 | 60 | 2015-04 a 2021-05 |  |
| Sugar · KG · Retail · Cochabamba City | 136 | 0 | 0 | 136 | 2009-01 a 2021-05 |  |
| Sugar · KG · Retail · Oruro City | 147 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Sugar · KG · Retail · Santa Cruz City | 147 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Sugar · KG · Retail · Sucre | 147 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Sugar · KG · Retail · Tarija City | 147 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Sugar · KG · Retail · Trinidad | 147 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Sugar · Libra · Retail · La Paz City | 82 | 0 | 0 | 82 | 2009-01 a 2019-03 |  |
| Sugar · Libra · Retail · Potosi | 82 | 0 | 0 | 82 | 2009-01 a 2019-03 |  |
| Sugar · Pound · Retail · Cobija | 106 | 14 | 92 | 14 | 2025-08 a 2026-10 | copia_de_otra_serie (91), mes_repetido (1) |
| Sugar · Pound · Retail · La Paz City | 136 | 0 | 1 | 135 | 2015-04 a 2026-10 | mes_repetido (1) |
| Sugar · Pound · Retail · Potosi | 60 | 0 | 0 | 60 | 2015-04 a 2021-05 |  |
| Sugar · Pound · Retail · Santa Cruz City | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Sugar · Pound · Retail · Sucre | 106 | 105 | 1 | 105 | 2018-01 a 2026-10 | mes_repetido (1) |
| Wheat flour (imported) · 46 KG · Wholesale · Cochabamba City | 169 | 0 | 0 | 169 | 2008-02 a 2022-06 |  |
| Wheat flour (imported) · 46 KG · Wholesale · La Paz City | 170 | 0 | 0 | 170 | 2008-01 a 2022-06 |  |
| Wheat flour (imported) · 46 KG · Wholesale · Oruro City | 163 | 0 | 0 | 163 | 2008-07 a 2022-06 |  |
| Wheat flour (imported) · 46 KG · Wholesale · Santa Cruz City | 164 | 0 | 0 | 164 | 2008-06 a 2022-06 |  |
| Wheat flour (imported) · 46 KG · Wholesale · Trinidad | 132 | 0 | 0 | 132 | 2010-04 a 2022-06 |  |
| Wheat flour (local) · 46 KG · Wholesale · Cochabamba City | 169 | 0 | 0 | 169 | 2008-01 a 2022-06 |  |
| Wheat flour (local) · 46 KG · Wholesale · La Paz City | 170 | 0 | 0 | 170 | 2008-01 a 2022-06 |  |
| Wheat flour (local) · 46 KG · Wholesale · Santa Cruz City | 163 | 0 | 0 | 163 | 2008-05 a 2022-06 |  |
| Wheat flour (local) · 46 KG · Wholesale · Trinidad | 127 | 0 | 0 | 127 | 2010-04 a 2022-06 |  |
| Wheat flour · KG · Retail · Cochabamba City | 214 | 0 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Wheat flour · KG · Retail · La Paz City | 214 | 51 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Wheat flour · KG · Retail · Oruro City | 214 | 0 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Wheat flour · KG · Retail · Potosi | 108 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Wheat flour · KG · Retail · Santa Cruz City | 214 | 0 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Wheat flour · KG · Retail · Sucre | 214 | 51 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
| Wheat flour · KG · Retail · Tarija City | 108 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Wheat flour · KG · Retail · Trinidad | 214 | 0 | 1 | 213 | 2009-01 a 2026-10 | mes_repetido (1) |
