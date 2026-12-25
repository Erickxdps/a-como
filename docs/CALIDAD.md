# Calidad de los datos

Los precios mes a mes de «¿A cómo?» salen de la base del Programa Mundial de Alimentos (PMA), que junta datos
oficiales de Bolivia. Es la serie abierta más completa que encontré, pero trae errores: precios por arroba
anotados como «kilo», filas que repiten las de otra ciudad, un mes con los precios del siguiente y productos
que cambian sin que cambie su nombre. Este documento cuenta qué se encontró y qué se hizo con cada dato.

Nunca se inventa un precio. Un dato dudoso no se muestra, y al lado queda guardado lo que decía la fuente.

Las cifras son de los datos hasta octubre de 2026 (`tests/datos/pma-hasta-2026-10.csv.gz`).

## En cifras

| | Todos | De tienda | Mayoristas |
|---|---:|---:|---:|
| Leídos | 24.959 | 19.625 | 5.334 |
| Se publican como venían | 19.060 | 13.727 | 5.333 |
| Solo cambia el nombre del producto | 1.926 | 1.926 | 0 |
| Cambia la unidad (en 316, también el nombre) | 2.761 | 2.761 | 0 |
| Apartados | 1.212 | 1.211 | 1 |
| **Publicables** | **23.747** | **18.414** | **5.333** |

Algunos publicables son el mismo precio con dos etiquetas en la misma ciudad. Contados una sola vez por
producto, ciudad y mes, la página muestra 17.620. Los mayoristas de esta base se guardan pero no se publican:
para eso está el SIIP, que sigue al día.

Por qué se apartaron los 1.212:

| Motivo | Datos | Qué quiere decir |
|---|---:|---|
| `copia_de_otra_serie` | 337 | Trae el número de otra ciudad o de otro producto. |
| `cambio_de_definicion` | 209 | La serie pasa a otro corte y no se sabe a cuál. Unirla mostraría un alza que no existió. |
| `otro_nombre_mismo_dato` | 209 | El mismo precio ya se publica desde la serie que le corresponde. |
| `mezcla_de_productos` | 183 | Parece el promedio de dos cosas distintas. |
| `unidad_no_comprobada` | 111 | No se sabe por qué cantidad es el precio. |
| `precios_de_otro_mes` | 104 | Toda la ciudad, o buena parte, trae los precios de otro mes. |
| `distinto_del_original` | 32 | El INE o la FAO publicaron otro número para ese mes, con más de 5% de diferencia. |
| `mes_repetido` | 16 | Dos meses seguidos idénticos en una ciudad, sin forma de saber cuál está mal. |
| `dos_precios_para_lo_mismo` | 9 | La ciudad tiene dos precios distintos para lo mismo; queda el que mejor encaja. |
| `salto_sin_explicacion` | 2 | Un precio suelto que se dispara y vuelve, sin que otra ciudad se mueva. |

Hay dos motivos más, que hoy no tienen ningún caso: `cambio_de_nivel` y `decision_por_revisar`. Aparecen si la
fuente cambia una unidad sin avisar (regla 6) o corrige los precios con los que se tomó una decisión.

## ¿Acierta?

El INE levanta casi todos estos precios y declara la unidad de cada uno; la FAO los publica con esa unidad.
`datos/fuente_original.csv` guarda 131 series de las dos, con 18.681 precios. En 12.956 datos el número de la
base del PMA es idéntico al de algún producto parecido de esas series, en la misma ciudad y el mismo mes: se
sabe que es el mismo precio y se puede comparar la unidad (`comprobar`, en `calidad/oficial.py`).

| | Datos | Unidad correcta |
|---|---:|---:|
| La base tal como viene | 12.956 | 11.125 (85,9%) |
| Lo publicado por la primera versión de las reglas | 12.019 | 11.915 (99,1%) |
| Lo publicado hoy | 12.734 | 12.734 (100%) |

La fila del medio es la que mide el método: esas reglas se escribieron sin conocer la respuesta. Fallaron en
una sola serie, el fideo de Potosí, que se tomó por kilo y es por media cuartilla (1,4375 kg). La última fila
da 100% porque hoy la fuente original es parte de las reglas: ya no mide nada, pero una prueba la vigila.

### Lo que esa medida no veía

El 99,1% habla solo de la **unidad**. Una segunda revisión, hecha aparte y comparando precio por precio con la
fuente original, encontró en lo que ya se publicaba errores de otra clase:

- **El mes apartado era el equivocado.** Noviembre y diciembre de 2025 son idénticos en la base, y la primera
  versión apartó diciembre. El INE muestra que el malo es noviembre.
- **Un mes repetido en una sola ciudad.** Santa Cruz trae en julio de 2026 los doce precios de junio.
- **Productos con el nombre de otro.** Lo que la base llama maíz amarillo es mote; en cinco ciudades la carne
  «con hueso» es pulpa desde 2021; cinco nombres de arroz son hoy el mismo «arroz de primera».
- **Precios sueltos falsos** que no llegaban a parecer un salto, como el pollo de Cochabamba a 20,15 en enero
  de 2026, cuando costaba 16,32.

De los 17.181 precios de tienda que publicaba la primera versión, 128 ahora están apartados, 312 tienen otra
unidad y 2.140 otro nombre. De ahí salieron la regla 2 y las decisiones con `producto_real`.

Queda un límite: los precios que no se parecen a ninguna serie del INE ni de la FAO no se pueden comprobar así.

## Qué se encontró

**Unidades cambiadas (2.761 datos en 32 series).** En Cochabamba el «kilo» de papa figura a 42 Bs en enero de
2018. Es el precio de la arroba, que trae 11,5 kilos: la misma fuente tiene otra serie rotulada «11.5 KG» con
el mismo número. En otros casos el cambio llega a mitad de la serie: en julio de 2022 la harina de Sucre pasa
de 6,14 a 18,06 (desde ahí es por cuartilla) y la de La Paz baja de 6,85 a 3,20 (desde ahí es por libra),
mientras Cochabamba sigue igual.

**Meses que no son los suyos.** En noviembre de 2025 el pollo de La Paz costó 24,70, pero la base trae 20,94,
que es el precio de diciembre. Pasa en las nueve ciudades y en todos los productos: el mes entero queda vacío.
Lo mismo ocurre en Santa Cruz en julio de 2026. En Cochabamba, en enero de 2026, repiten diciembre solo la
carne, el pollo, el huevo, la leche y el pan. En Cobija, abril y mayo de 2016 son idénticos en los ocho
productos y no hay otra fuente para saber cuál está mal: se apartan los dos.

**Filas mezcladas.** El fideo de La Paz trae el precio del pollo de Sucre en 61 meses. El azúcar y la leche de Cobija repiten los de Sucre en 91 y
89 meses, y el arroz de buena calidad de Cochabamba repite uno de Sucre en 91. Todo eso termina en julio de
2025: desde agosto cada serie vuelve a tener números propios.

**Productos con el nombre de otro (2.242 datos en 21 series).** Se reconocen porque traen, mes a mes, el mismo
número que el INE o la FAO publican para otro producto en esa ciudad:

| En la base | Qué es | Dónde |
|---|---|---|
| Carne de res «con hueso» | Pulpa corriente | Cobija, Oruro, Potosí, Tarija y Trinidad en algunos meses de 2018 a 2020 y siempre desde junio de 2021; Santa Cruz desde enero de 2026 |
| Arroz grano de oro, de buena calidad, grano largo y estaquilla | Arroz de primera | La Paz, Oruro, Potosí y Tarija desde 2009; Cobija, Cochabamba, Sucre y Trinidad desde 2018 |
| Arroz grano mediano | Arroz de segunda | Trinidad desde 2018 |
| Maíz amarillo | Mote, por libra en La Paz y por 250 gramos en Oruro | Toda la serie |
| Papa imilla | Papa holandesa | Trinidad |
| Papa imilla | Papa imilla negra | Potosí, de 2018 a 2025 |

Con los nombres corregidos hay un solo arroz de primera para comparar entre nueve ciudades, y la carne de
Tarija ya no «sube» de 30,67 a 39,33 de un mes a otro.

**Promedios de cosas distintas (183 datos).** La papa de Cobija salta entre 7 y 24 Bs. En los 61 meses altos
parece el promedio entre el kilo de Cobija y la arroba de Sucre: al deshacer la cuenta queda un kilo de entre
6,3 y 9,4 Bs, parejo y creíble. Lo mismo parece pasar con el huevo de Cobija y con el de Trinidad.

**Cambios que no se pudieron identificar.** La carne de Santa Cruz alterna hasta mayo de 2021 dos cortes con
hueso de distinto precio, y la de Cochabamba sube 17% de golpe en enero de 2018. Esos tramos quedan apartados.

## Cómo se decidió

Seis reglas, siempre en este orden (`calidad/revision.py`). Lo que aparta una ya no lo mira la siguiente:

1. **Decisiones escritas.** Son 76 y están en `datos/decisiones.json`: en qué unidad está de verdad el precio,
   qué producto es, o por qué se aparta. Cada una lleva sus meses y su evidencia en una frase. Las que corrigen
   algo guardan también dos precios que traía la fuente ese día: si los cambia, la decisión deja de valer y sus
   precios se apartan, para no corregir dos veces lo mismo.
2. **Fuente original.** Si en una ciudad y un mes hay tres precios o más que no son los que publicó el INE o la
   FAO, y son más que los que sí coinciden, se aparta todo ese mes en esa ciudad. Un precio suelto que difiere
   más de 5% se aparta solo. Solo se juzgan las series que en los meses de alrededor sí coinciden.
3. **Mes repetido.** Si al menos 9 de cada 10 precios de una ciudad son idénticos a los del mes anterior, uno de
   los dos meses está mal. Se queda el que confirma la fuente original; si no se sabe, salen los dos. Hacen falta
   siete productos o más: con seis ya pasó que se repitieran todos de verdad (Cobija, septiembre de 2023).
4. **Copia.** Si dos ciudades traen el mismo número en 20 meses o más, sin contar los redondos y con al menos 5
   precios distintos, una es copia. Queda la que se registra desde antes.
5. **Salto suelto.** Si un precio queda una vez y media por encima o por debajo de los meses de antes y de los
   de después, y ninguna otra ciudad se movió, se aparta. En los primeros meses de una serie, donde no hay un
   antes, se exige el doble.
6. **Otro nivel.** Si un precio de tienda pasa de 1,8 veces el anterior, o baja en esa proporción, se aparta aunque
   se mantenga y aunque pase en todas las ciudades. También si encaja mejor sin la conversión que le toca: es la
   señal de que la fuente corrigió su etiqueta. Una serie que recién empieza se compara con las otras ciudades: no puede estar
   a más de 2,2 veces. Vuelve si lo confirma la fuente original o si alguien escribe la decisión.

Las alzas de verdad pasan. La carne sube en las nueve ciudades entre 2024 y 2025 y se publica. El pollo de La Paz
a 32 Bs en junio de 2026 también, porque Oruro subió ese mismo mes. El pan estuvo años a 0,50 y luego subió: como
el alza se quedó, no se toca.

Los límites salen de los datos. Entre 17.965 precios buenos, solo dos cambiaron más que eso de un mes a otro: el pan
de Tarija en agosto de 2013 y la papa de Cochabamba en febrero de 2020. A los dos los confirma la fuente original.

## Los meses que vienen

Todo lo anterior mira hacia atrás, con la respuesta a la vista. Estas pruebas miran hacia adelante.

**La historia, mes a mes.** `calidad/historia.py` revisa cada mes desde 2010 con los datos que había hasta entonces
y sin la fuente original de ese mes, que llega después. De 18.871 precios de tienda:

| Al llegar | Datos |
|---|---:|
| Se publica y sigue publicado | 17.640 |
| Se publica y sale después | 239 |
| Se aparta y sigue apartado | 972 |
| Se aparta de más, hasta que lo confirma la fuente original | 20 |

De lo que se publica al llegar, el 1,3% sale después. Son 123 copias, que no se reconocen hasta juntar 20 meses; 88
precios de noviembre de 2025, que eran los de diciembre y solo se nota al comparar con el INE; y otros 28. Salen
cuando llega el dato que los delata, porque en cada recolección se revisa todo de nuevo. La prueba tiene una ventaja:
las 76 decisiones ya estaban escritas. Se repite con
`python -m calidad.historia tests/datos/pma-hasta-2026-10.csv.gz 2010-01`.

**Unidades que cambian sin aviso.** Inventé nueve meses parecidos a octubre de 2026 y fui dañando las 88 series de
tienda, una por vez, como si pasaran a venderse por libra, por cuartilla, por arroba o al doble. De 3.168 precios
dañados no se publicó ninguno; sin dañar nada, no se apartó ninguno. Tampoco se publicó nada falso al corregir de
golpe las 30 etiquetas que hoy están mal (120 precios), ni al cambiar un producto en todas las ciudades el mismo mes
(1.408). Puede pasar: en julio de 2022 la fuente cambió la unidad de cinco series a la vez. Las pruebas repiten una
parte de esto en cada cambio.

Lo que no se nota:

- **Un cambio chico.** De 400 gramos a una libra hay 15%. Solo se aparta si ese mes la fuente corrige también otras.
- **Una serie nueva que nace mal rotulada**, como 21 en enero de 2018, si su precio no queda muy lejos del de las otras
  ciudades. En la simulación se notan 86 de 88 si es por arroba y 80 si es por cuartilla, pero solo 32 si es por libra.
  Por eso cada recolección avisa qué series empezaron, para comprobarlas a mano.
- **Un mes con los precios de otro**, si no repite casi entero al anterior. Se ve al comparar con el INE y la FAO, y
  `datos/fuente_original.csv` llega hasta noviembre de 2026: después hay que completarlo a mano.

Y al revés: un alza real de 1,8 veces de un mes a otro saldría apartada hasta agregar su número a ese archivo. Es a
propósito. Se prefiere un hueco a un precio falso.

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
| Pollo | Santa Cruz | 1,14 | 1,15 | 1,10 | 1,12 | 1,11 | 1,10 | 1,09 | 1,21 |
| Pollo | Sucre | 1,29 | 1,25 | 1,17 | 1,20 | 1,18 | 1,22 | 1,08 | – |
| Pollo | Tarija | 1,06 | 1,11 | 1,08 | 1,04 | 1,12 | 1,11 | 1,10 | – |
| Pollo | Trinidad | 1,02 | – | 1,05 | 1,05 | 1,04 | 1,21 | – | – |
| Carne de res | Cobija | 1,48 | – | 1,38 | 1,46 | 1,54 | – | – | – |
| Carne de res | Cochabamba | 1,39 | 1,39 | 1,28 | 1,25 | 1,27 | 1,27 | 1,22 | – |
| Carne de res | La Paz | 1,34 | 1,36 | 1,36 | 1,28 | 1,31 | 1,30 | – | 1,39 |
| Carne de res | Oruro | 1,17 | 1,20 | 1,27 | 1,18 | 1,24 | 1,26 | 1,14 | – |
| Carne de res | Potosí | 1,88 | 1,40 | 1,80 | 1,68 | 1,76 | 1,78 | 1,61 | – |
| Carne de res | Santa Cruz | – | – | 1,48 | 1,60 | 1,42 | 1,36 | 1,25 | 1,52 |
| Carne de res | Sucre | 1,27 | 1,38 | 1,27 | 1,25 | 1,28 | 1,24 | 1,18 | – |
| Carne de res | Tarija | 1,80 | 1,58 | 1,76 | 1,78 | 2,01 | 1,94 | 1,55 | – |
| Carne de res | Trinidad | 1,70 | – | 1,67 | 1,67 | 1,64 | 1,65 | – | – |
| Arroz de primera | Cochabamba | 1,28 | 1,26 | 1,29 | – | – | – | 1,11 | – |
| Arroz de primera | La Paz | 1,29 | 1,31 | 1,38 | 1,39 | 1,42 | 1,31 | 1,21 | 1,23 |
| Arroz de primera | Oruro | 1,45 | 1,37 | 1,32 | 1,40 | 1,40 | 1,23 | 1,19 | – |
| Arroz de primera | Potosí | 1,42 | 1,47 | 1,45 | 1,39 | 1,37 | 1,12 | 1,22 | – |
| Arroz de primera | Santa Cruz | 1,21 | 1,18 | 1,36 | 1,35 | 1,37 | 1,28 | 1,15 | 1,33 |
| Arroz de primera | Sucre | 1,61 | 1,58 | 1,56 | 1,53 | 1,44 | 1,54 | 1,24 | – |
| Arroz de primera | Tarija | 0,85 | 1,30 | 0,96 | 0,88 | 0,88 | 1,05 | 1,02 | – |
| Arroz de primera | Trinidad | 1,85 | – | 1,83 | 1,84 | 1,82 | 2,18 | – | – |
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
| Fideo | Santa Cruz | 1,26 | 1,18 | 1,32 | 1,24 | 1,22 | 1,19 | 1,23 | 1,18 |
| Fideo | Sucre | 1,32 | 1,31 | 1,14 | 1,15 | 1,15 | 1,20 | 1,14 | – |
| Fideo | Tarija | 1,50 | 1,49 | 1,30 | 1,19 | 1,20 | 1,23 | 1,25 | – |
| Fideo | Trinidad | 1,53 | – | 2,09 | 1,27 | 1,21 | 1,18 | – | – |
| Harina | Cochabamba | 1,56 | 1,56 | 1,43 | 1,39 | 1,36 | 1,44 | – | – |
| Harina | La Paz | 1,52 | 1,55 | 1,56 | 1,33 | 1,26 | 1,39 | 1,29 | 1,30 |
| Harina | Oruro | – | – | – | – | – | – | 1,10 | – |
| Harina | Santa Cruz | 1,28 | 1,36 | 1,26 | 1,25 | 1,20 | 1,25 | 1,23 | 1,29 |
| Harina | Sucre | – | – | – | 1,15 | 1,11 | 1,22 | – | – |
| Harina | Trinidad | 1,09 | – | 1,21 | 1,19 | 1,15 | 1,24 | – | – |
| Papa imilla | Cobija | 1,16 | – | 1,35 | – | – | – | – | – |
| Papa imilla | Cochabamba | 1,15 | 1,25 | 1,40 | 1,21 | 1,39 | 1,44 | 1,44 | – |
| Papa imilla | La Paz | 1,22 | 1,28 | 1,39 | 1,25 | 1,19 | 1,24 | 1,19 | 1,03 |
| Papa imilla | Oruro | 1,18 | 1,24 | 1,27 | 1,13 | 1,13 | 1,27 | 1,22 | – |
| Papa imilla | Potosí | 1,18 | 1,05 | 1,34 | – | – | – | – | – |
| Papa imilla | Santa Cruz | 1,77 | 1,69 | 1,56 | 1,38 | 1,47 | 1,51 | 1,49 | 1,30 |
| Papa imilla | Sucre | 1,22 | 1,21 | 1,22 | 1,22 | 1,07 | 1,22 | 1,25 | – |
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

El mayorista de la res es en gancho, el del huevo es del grande y el de la leche es de la envasada, que
cuesta más que la cruda: por eso esa fila queda debajo de 1. En Tarija el INE da un arroz de primera más barato
que el que el SIIP anota al por mayor en 2019, 2022 y 2023. No se sabe por qué; es la única excepción que acepta
la prueba (`tests/test_calidad_mayorista.py`).

El SIIP también tiene errores sueltos, así que sirve para comprobar y no para decidir. Antes de 2019 no hay
con qué comparar por este lado.

## Qué queda en duda

- **Pan de Tarija.** De junio de 2021 a septiembre de 2025 figura a 5,00 y la FAO lo publica a 1,00. Puede ser
  una bolsa de cinco, pero nada lo dice. Esos 52 meses, y otros 30 a mitad de precio, no se publican.
- **Cochabamba, enero de 2026.** Se sabe que el pollo repite diciembre porque el INE publicó otro número. La
  carne, el huevo, la leche y el pan también lo repiten, pero ahí no hay con qué comparar: se apartaron por
  sospecha.
- **Papa holandesa de Santa Cruz, de 2010 a 2012.** No se sabe por qué cantidad es. Desde 2018 va por 3 libras.
- **Junio y julio de 2021.** De 52 precios de harina, arroz y leche, 36 son números enteros. La diferencia con
  el INE suele ser de centavos y se publican; los que pasan de 5% se apartan.
- **Copias de número redondo.** De 2018 a mediados de 2020 la leche de Cobija y la de Sucre están las dos a
  5,00. Se apartan por ser parte de la misma copia, pero ese tramo solo no alcanza para probarlo.
- **Cinco nombres que no se pueden volver a comprobar aquí.** El mote, la papa holandesa de Trinidad y la de
  Santa Cruz, la papa imilla negra de Potosí y el arroz de segunda de Trinidad se reconocieron con una tabla del
  INE que no está en el repositorio (ver [FUENTES.md](FUENTES.md)).

## Serie por serie

Los nombres son los de la fuente. La tabla se rehace con
`python -m calidad.informe tests/datos/pma-hasta-2026-10.csv.gz`.

| Serie de la fuente | Leídos | Con otra unidad | Con otro nombre | Apartados | Publicados | Tramo publicado | Por qué se apartó |
|---|---:|---:|---:|---:|---:|---|---|
| Bread (wheat) · KG · Retail · Potosi | 73 | 73 | 0 | 0 | 73 | 2009-02 a 2020-03 |  |
| Bread (wheat) · Unit · Retail · Cobija | 153 | 0 | 0 | 3 | 150 | 2010-01 a 2026-10 | mes_repetido (2), precios_de_otro_mes (1) |
| Bread (wheat) · Unit · Retail · Cochabamba City | 212 | 0 | 0 | 7 | 205 | 2009-01 a 2026-10 | distinto_del_original (4), precios_de_otro_mes (2), copia_de_otra_serie (1) |
| Bread (wheat) · Unit · Retail · La Paz City | 211 | 0 | 0 | 1 | 210 | 2009-02 a 2026-10 | precios_de_otro_mes (1) |
| Bread (wheat) · Unit · Retail · Oruro City | 147 | 0 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Bread (wheat) · Unit · Retail · Potosi | 153 | 0 | 0 | 1 | 152 | 2010-01 a 2026-10 | precios_de_otro_mes (1) |
| Bread (wheat) · Unit · Retail · Santa Cruz City | 212 | 0 | 0 | 2 | 210 | 2009-01 a 2026-10 | precios_de_otro_mes (2) |
| Bread (wheat) · Unit · Retail · Sucre | 212 | 0 | 0 | 2 | 210 | 2009-01 a 2026-10 | precios_de_otro_mes (1), distinto_del_original (1) |
| Bread (wheat) · Unit · Retail · Tarija City | 212 | 0 | 0 | 83 | 129 | 2009-01 a 2026-10 | unidad_no_comprobada (82), precios_de_otro_mes (1) |
| Bread (wheat) · Unit · Retail · Trinidad | 212 | 0 | 0 | 2 | 210 | 2009-01 a 2026-10 | distinto_del_original (1), precios_de_otro_mes (1) |
| Eggs · Unit · Retail · Cobija | 136 | 0 | 0 | 64 | 72 | 2015-04 a 2026-10 | mezcla_de_productos (61), mes_repetido (2), precios_de_otro_mes (1) |
| Eggs · Unit · Retail · Cochabamba City | 136 | 0 | 0 | 2 | 134 | 2015-04 a 2026-10 | precios_de_otro_mes (2) |
| Eggs · Unit · Retail · La Paz City | 136 | 0 | 0 | 1 | 135 | 2015-04 a 2026-10 | precios_de_otro_mes (1) |
| Eggs · Unit · Retail · Oruro City | 136 | 0 | 0 | 1 | 135 | 2015-04 a 2026-10 | precios_de_otro_mes (1) |
| Eggs · Unit · Retail · Potosi | 136 | 0 | 0 | 1 | 135 | 2015-04 a 2026-10 | precios_de_otro_mes (1) |
| Eggs · Unit · Retail · Santa Cruz City | 136 | 0 | 0 | 2 | 134 | 2015-04 a 2026-10 | precios_de_otro_mes (2) |
| Eggs · Unit · Retail · Sucre | 136 | 0 | 0 | 1 | 135 | 2015-04 a 2026-10 | precios_de_otro_mes (1) |
| Eggs · Unit · Retail · Tarija City | 136 | 0 | 0 | 1 | 135 | 2015-04 a 2026-10 | precios_de_otro_mes (1) |
| Eggs · Unit · Retail · Trinidad | 132 | 0 | 0 | 62 | 70 | 2015-07 a 2026-10 | mezcla_de_productos (61), precios_de_otro_mes (1) |
| Maize (yellow) · 46 KG · Wholesale · Cochabamba City | 164 | 0 | 0 | 1 | 163 | 2008-06 a 2022-06 | salto_sin_explicacion (1) |
| Maize (yellow) · 46 KG · Wholesale · La Paz City | 165 | 0 | 0 | 0 | 165 | 2008-06 a 2022-06 |  |
| Maize (yellow) · 46 KG · Wholesale · Oruro City | 146 | 0 | 0 | 0 | 146 | 2008-07 a 2022-06 |  |
| Maize (yellow) · 46 KG · Wholesale · Santa Cruz City | 163 | 0 | 0 | 0 | 163 | 2008-06 a 2022-06 |  |
| Maize (yellow) · 46 KG · Wholesale · Trinidad | 132 | 0 | 0 | 0 | 132 | 2010-04 a 2022-06 |  |
| Maize (yellow) · Pound · Retail · La Paz City | 106 | 0 | 105 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Maize (yellow) · Pound · Retail · Oruro City | 106 | 105 | 105 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (beef, chops with bones) · KG · Retail · Cobija | 190 | 0 | 75 | 3 | 187 | 2010-01 a 2026-10 | mes_repetido (2), precios_de_otro_mes (1) |
| Meat (beef, chops with bones) · KG · Retail · Cochabamba City | 190 | 0 | 0 | 87 | 103 | 2018-01 a 2026-10 | cambio_de_definicion (84), precios_de_otro_mes (2), salto_sin_explicacion (1) |
| Meat (beef, chops with bones) · KG · Retail · La Paz City | 190 | 0 | 0 | 1 | 189 | 2010-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (beef, chops with bones) · KG · Retail · Oruro City | 190 | 0 | 74 | 2 | 188 | 2010-01 a 2026-10 | distinto_del_original (1), precios_de_otro_mes (1) |
| Meat (beef, chops with bones) · KG · Retail · Potosi | 190 | 0 | 75 | 1 | 189 | 2010-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (beef, chops with bones) · KG · Retail · Santa Cruz City | 190 | 0 | 9 | 127 | 63 | 2021-06 a 2026-10 | cambio_de_definicion (125), precios_de_otro_mes (2) |
| Meat (beef, chops with bones) · KG · Retail · Sucre | 189 | 0 | 0 | 1 | 188 | 2010-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (beef, chops with bones) · KG · Retail · Tarija City | 190 | 0 | 75 | 1 | 189 | 2010-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (beef, chops with bones) · KG · Retail · Trinidad | 188 | 0 | 75 | 1 | 187 | 2010-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (chicken, whole) · 46 KG · Wholesale · Cochabamba City | 144 | 0 | 0 | 0 | 144 | 2008-03 a 2020-02 |  |
| Meat (chicken, whole) · 46 KG · Wholesale · La Paz City | 146 | 0 | 0 | 0 | 146 | 2008-01 a 2020-02 |  |
| Meat (chicken, whole) · 46 KG · Wholesale · Oruro City | 140 | 0 | 0 | 0 | 140 | 2008-07 a 2020-02 |  |
| Meat (chicken, whole) · 46 KG · Wholesale · Santa Cruz City | 141 | 0 | 0 | 0 | 141 | 2008-04 a 2020-02 |  |
| Meat (chicken, whole) · 46 KG · Wholesale · Trinidad | 116 | 0 | 0 | 0 | 116 | 2010-04 a 2020-01 |  |
| Meat (chicken, whole) · KG · Retail · Cobija | 190 | 0 | 0 | 3 | 187 | 2010-01 a 2026-10 | mes_repetido (2), precios_de_otro_mes (1) |
| Meat (chicken, whole) · KG · Retail · Cochabamba City | 212 | 0 | 0 | 2 | 210 | 2009-01 a 2026-10 | precios_de_otro_mes (1), distinto_del_original (1) |
| Meat (chicken, whole) · KG · Retail · La Paz City | 212 | 0 | 0 | 1 | 211 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (chicken, whole) · KG · Retail · Oruro City | 212 | 0 | 0 | 1 | 211 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (chicken, whole) · KG · Retail · Potosi | 212 | 0 | 0 | 1 | 211 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (chicken, whole) · KG · Retail · Santa Cruz City | 212 | 0 | 0 | 3 | 209 | 2009-01 a 2026-10 | precios_de_otro_mes (2), distinto_del_original (1) |
| Meat (chicken, whole) · KG · Retail · Sucre | 212 | 0 | 0 | 1 | 211 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (chicken, whole) · KG · Retail · Tarija City | 212 | 0 | 0 | 1 | 211 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Meat (chicken, whole) · KG · Retail · Trinidad | 212 | 0 | 0 | 1 | 211 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Milk (non-pasteurized) · L · Retail · Cobija | 106 | 0 | 0 | 92 | 14 | 2025-08 a 2026-10 | copia_de_otra_serie (91), precios_de_otro_mes (1) |
| Milk (non-pasteurized) · L · Retail · Cochabamba City | 214 | 0 | 0 | 2 | 212 | 2009-01 a 2026-10 | precios_de_otro_mes (2) |
| Milk (non-pasteurized) · L · Retail · La Paz City | 108 | 0 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Milk (non-pasteurized) · L · Retail · Oruro City | 214 | 51 | 0 | 1 | 213 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Milk (non-pasteurized) · L · Retail · Potosi | 108 | 0 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Milk (non-pasteurized) · L · Retail · Santa Cruz City | 214 | 0 | 0 | 2 | 212 | 2009-01 a 2026-10 | precios_de_otro_mes (2) |
| Milk (non-pasteurized) · L · Retail · Sucre | 214 | 0 | 0 | 1 | 213 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Milk (non-pasteurized) · L · Retail · Tarija City | 214 | 0 | 0 | 1 | 213 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Milk (non-pasteurized) · L · Retail · Trinidad | 214 | 0 | 0 | 2 | 212 | 2009-01 a 2026-10 | distinto_del_original (1), precios_de_otro_mes (1) |
| Noodles (short) · KG · Retail · Cobija | 113 | 0 | 0 | 2 | 111 | 2010-01 a 2021-05 | mes_repetido (2) |
| Noodles (short) · KG · Retail · Oruro City | 114 | 0 | 0 | 0 | 114 | 2010-01 a 2021-05 |  |
| Noodles (short) · KG · Retail · Santa Cruz City | 114 | 0 | 0 | 0 | 114 | 2010-01 a 2021-05 |  |
| Noodles (short) · KG · Retail · Sucre | 112 | 0 | 0 | 0 | 112 | 2010-01 a 2021-05 |  |
| Noodles (short) · KG · Retail · Tarija City | 114 | 0 | 0 | 0 | 114 | 2010-01 a 2021-05 |  |
| Noodles (short) · KG · Retail · Trinidad | 110 | 0 | 0 | 0 | 110 | 2010-01 a 2021-05 |  |
| Noodles (short) · Pound · Retail · Cobija | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Noodles (short) · Pound · Retail · Cochabamba City | 190 | 0 | 0 | 1 | 189 | 2010-01 a 2026-10 | precios_de_otro_mes (1) |
| Noodles (short) · Pound · Retail · La Paz City | 190 | 0 | 0 | 62 | 128 | 2010-01 a 2026-10 | copia_de_otra_serie (51), distinto_del_original (10), precios_de_otro_mes (1) |
| Noodles (short) · Pound · Retail · Oruro City | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Noodles (short) · Pound · Retail · Potosi | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Noodles (short) · Pound · Retail · Santa Cruz City | 106 | 104 | 0 | 2 | 104 | 2018-01 a 2026-10 | precios_de_otro_mes (2) |
| Noodles (short) · Pound · Retail · Sucre | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Noodles (short) · Pound · Retail · Tarija City | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Noodles (short) · Pound · Retail · Trinidad | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Potatoes (Dutch) · 11.5 KG · Retail · Cochabamba City | 29 | 0 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · 11.5 KG · Retail · La Paz City | 29 | 0 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · 11.5 KG · Retail · Potosi | 29 | 0 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · 11.5 KG · Retail · Sucre | 29 | 0 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · Cuartilla · Retail · Oruro City | 29 | 0 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · Cuartilla · Retail · Tarija City | 29 | 0 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Potatoes (Dutch) · KG · Retail · Cochabamba City | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Potatoes (Dutch) · KG · Retail · Potosi | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Potatoes (Dutch) · KG · Retail · Santa Cruz City | 106 | 104 | 0 | 2 | 104 | 2018-01 a 2026-10 | precios_de_otro_mes (2) |
| Potatoes (Dutch) · KG · Retail · Tarija City | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Potatoes (Dutch) · Pound · Retail · Santa Cruz City | 29 | 0 | 0 | 29 | 0 | nada | unidad_no_comprobada (29) |
| Potatoes (Irish, imilla) · 11.5 KG · Retail · Cochabamba City | 136 | 0 | 0 | 1 | 135 | 2009-01 a 2021-05 | distinto_del_original (1) |
| Potatoes (Irish, imilla) · 11.5 KG · Retail · La Paz City | 147 | 0 | 0 | 3 | 144 | 2009-01 a 2021-05 | dos_precios_para_lo_mismo (3) |
| Potatoes (Irish, imilla) · 11.5 KG · Retail · Potosi | 147 | 0 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Potatoes (Irish, imilla) · 11.5 KG · Retail · Sucre | 147 | 0 | 0 | 2 | 145 | 2009-01 a 2021-05 | dos_precios_para_lo_mismo (2) |
| Potatoes (Irish, imilla) · 46 KG · Wholesale · Cochabamba City | 146 | 0 | 0 | 0 | 146 | 2008-01 a 2020-02 |  |
| Potatoes (Irish, imilla) · 46 KG · Wholesale · La Paz City | 146 | 0 | 0 | 0 | 146 | 2008-01 a 2020-02 |  |
| Potatoes (Irish, imilla) · 46 KG · Wholesale · Oruro City | 140 | 0 | 0 | 0 | 140 | 2008-07 a 2020-02 |  |
| Potatoes (Irish, imilla) · 46 KG · Wholesale · Santa Cruz City | 141 | 0 | 0 | 0 | 141 | 2008-05 a 2020-02 |  |
| Potatoes (Irish, imilla) · 46 KG · Wholesale · Trinidad | 117 | 0 | 0 | 0 | 117 | 2010-04 a 2020-01 |  |
| Potatoes (Irish, imilla) · Cuartilla · Retail · Oruro City | 85 | 0 | 0 | 4 | 81 | 2012-06 a 2021-05 | dos_precios_para_lo_mismo (4) |
| Potatoes (Irish, imilla) · Cuartilla · Retail · Tarija City | 85 | 0 | 0 | 0 | 85 | 2012-06 a 2021-05 |  |
| Potatoes (Irish, imilla) · KG · Retail · Cobija | 190 | 0 | 0 | 64 | 126 | 2010-01 a 2026-10 | mezcla_de_productos (61), mes_repetido (2), precios_de_otro_mes (1) |
| Potatoes (Irish, imilla) · KG · Retail · Cochabamba City | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Potatoes (Irish, imilla) · KG · Retail · La Paz City | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Potatoes (Irish, imilla) · KG · Retail · Oruro City | 214 | 78 | 0 | 1 | 213 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Potatoes (Irish, imilla) · KG · Retail · Potosi | 106 | 105 | 95 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Potatoes (Irish, imilla) · KG · Retail · Santa Cruz City | 106 | 104 | 0 | 2 | 104 | 2018-01 a 2026-10 | precios_de_otro_mes (2) |
| Potatoes (Irish, imilla) · KG · Retail · Sucre | 106 | 104 | 0 | 2 | 104 | 2018-01 a 2026-10 | precios_de_otro_mes (1), distinto_del_original (1) |
| Potatoes (Irish, imilla) · KG · Retail · Tarija City | 157 | 90 | 0 | 1 | 156 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Potatoes (Irish, imilla) · KG · Retail · Trinidad | 212 | 0 | 210 | 2 | 210 | 2009-01 a 2026-10 | distinto_del_original (1), precios_de_otro_mes (1) |
| Potatoes (Irish, imilla) · Libra · Retail · Santa Cruz City | 66 | 0 | 0 | 0 | 66 | 2009-01 a 2020-03 |  |
| Potatoes (Irish, imilla) · Pound · Retail · Santa Cruz City | 85 | 37 | 0 | 2 | 83 | 2012-06 a 2021-05 | distinto_del_original (2) |
| Potatoes (black) · KG · Retail · Trinidad | 29 | 0 | 0 | 0 | 29 | 2010-01 a 2012-05 |  |
| Quinoa · 46 KG · Wholesale · Cochabamba City | 140 | 0 | 0 | 0 | 140 | 2010-07 a 2022-06 |  |
| Quinoa · 46 KG · Wholesale · La Paz City | 109 | 0 | 0 | 0 | 109 | 2010-07 a 2022-06 |  |
| Quinoa · 46 KG · Wholesale · Trinidad | 63 | 0 | 0 | 0 | 63 | 2010-09 a 2017-01 |  |
| Rice (Grano de Oro) · KG · Retail · Cochabamba City | 108 | 0 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Rice (Grano de Oro) · KG · Retail · La Paz City | 214 | 51 | 213 | 1 | 213 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Rice (Grano de Oro) · KG · Retail · Oruro City | 162 | 0 | 162 | 0 | 162 | 2009-01 a 2022-06 |  |
| Rice (Grano de Oro) · KG · Retail · Potosi | 214 | 51 | 211 | 3 | 211 | 2009-01 a 2026-10 | distinto_del_original (2), precios_de_otro_mes (1) |
| Rice (carolina 2da) · KG · Retail · Cochabamba City | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Rice (carolina 2da) · KG · Retail · La Paz City | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Rice (carolina 2da) · KG · Retail · Santa Cruz City | 212 | 0 | 0 | 14 | 198 | 2009-01 a 2026-10 | copia_de_otra_serie (12), precios_de_otro_mes (2) |
| Rice (carolina 2da) · KG · Retail · Trinidad | 6 | 0 | 0 | 0 | 6 | 2018-01 a 2018-06 |  |
| Rice (carolina, 1st) · KG · Retail · Santa Cruz City | 214 | 0 | 0 | 2 | 212 | 2009-01 a 2026-10 | precios_de_otro_mes (2) |
| Rice (estaquilla) · Cuartilla · Retail · Cochabamba City | 59 | 0 | 30 | 0 | 59 | 2010-01 a 2021-05 |  |
| Rice (estaquilla) · Cuartilla · Retail · Potosi | 114 | 0 | 0 | 30 | 84 | 2010-01 a 2017-12 | otro_nombre_mismo_dato (30) |
| Rice (estaquilla) · KG · Retail · Cobija | 30 | 0 | 30 | 0 | 30 | 2018-01 a 2021-05 |  |
| Rice (estaquilla) · KG · Retail · Cochabamba City | 79 | 0 | 0 | 0 | 79 | 2009-01 a 2017-12 |  |
| Rice (estaquilla) · KG · Retail · La Paz City | 22 | 0 | 0 | 0 | 22 | 2009-01 a 2016-11 |  |
| Rice (estaquilla) · KG · Retail · Oruro City | 138 | 0 | 0 | 30 | 108 | 2009-01 a 2017-12 | otro_nombre_mismo_dato (30) |
| Rice (estaquilla) · KG · Retail · Potosi | 22 | 0 | 0 | 0 | 22 | 2009-01 a 2016-11 |  |
| Rice (estaquilla) · KG · Retail · Santa Cruz City | 30 | 0 | 0 | 30 | 0 | nada | otro_nombre_mismo_dato (30) |
| Rice (estaquilla) · KG · Retail · Sucre | 137 | 0 | 0 | 29 | 108 | 2009-01 a 2017-12 | otro_nombre_mismo_dato (29) |
| Rice (estaquilla) · KG · Retail · Tarija City | 30 | 0 | 0 | 30 | 0 | nada | otro_nombre_mismo_dato (30) |
| Rice (estaquilla) · KG · Retail · Trinidad | 30 | 0 | 0 | 30 | 0 | nada | otro_nombre_mismo_dato (30) |
| Rice (estaquilla) · Pound · Retail · La Paz City | 114 | 0 | 0 | 30 | 84 | 2010-01 a 2017-12 | otro_nombre_mismo_dato (30) |
| Rice (good quality) · Cuartilla · Retail · Cochabamba City | 55 | 0 | 0 | 0 | 55 | 2012-06 a 2017-12 |  |
| Rice (good quality) · KG · Retail · Cochabamba City | 106 | 14 | 14 | 92 | 14 | 2025-08 a 2026-10 | copia_de_otra_serie (91), precios_de_otro_mes (1) |
| Rice (good quality) · KG · Retail · Oruro City | 161 | 0 | 159 | 2 | 159 | 2012-06 a 2026-10 | distinto_del_original (1), precios_de_otro_mes (1) |
| Rice (high quality) · 46 KG · Wholesale · Cochabamba City | 7 | 0 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (high quality) · 46 KG · Wholesale · La Paz City | 7 | 0 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (high quality) · 46 KG · Wholesale · Oruro City | 7 | 0 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (high quality) · 46 KG · Wholesale · Santa Cruz City | 7 | 0 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (high quality) · 46 KG · Wholesale · Trinidad | 7 | 0 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (long grain) · KG · Retail · Sucre | 212 | 0 | 104 | 2 | 210 | 2009-01 a 2026-10 | precios_de_otro_mes (1), distinto_del_original (1) |
| Rice (long grain) · KG · Retail · Tarija City | 212 | 0 | 211 | 1 | 211 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Rice (long grain) · KG · Retail · Trinidad | 212 | 0 | 105 | 1 | 211 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Rice (medium grain) · KG · Retail · Cobija | 84 | 0 | 0 | 2 | 82 | 2010-01 a 2017-12 | mes_repetido (2) |
| Rice (medium grain) · KG · Retail · Trinidad | 135 | 0 | 105 | 1 | 134 | 2010-01 a 2026-10 | precios_de_otro_mes (1) |
| Rice (medium quality) · 46 KG · Wholesale · Cochabamba City | 7 | 0 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (medium quality) · 46 KG · Wholesale · La Paz City | 7 | 0 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (medium quality) · 46 KG · Wholesale · Oruro City | 7 | 0 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (medium quality) · 46 KG · Wholesale · Santa Cruz City | 7 | 0 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (medium quality) · 46 KG · Wholesale · Trinidad | 7 | 0 | 0 | 0 | 7 | 2021-11 a 2022-06 |  |
| Rice (ordinary, first quality) · 46 KG · Wholesale · Cochabamba City | 133 | 0 | 0 | 0 | 133 | 2010-07 a 2021-10 |  |
| Rice (ordinary, first quality) · 46 KG · Wholesale · La Paz City | 133 | 0 | 0 | 0 | 133 | 2010-07 a 2021-10 |  |
| Rice (ordinary, first quality) · 46 KG · Wholesale · Oruro City | 133 | 0 | 0 | 0 | 133 | 2010-07 a 2021-10 |  |
| Rice (ordinary, first quality) · 46 KG · Wholesale · Santa Cruz City | 132 | 0 | 0 | 0 | 132 | 2010-07 a 2021-10 |  |
| Rice (ordinary, first quality) · 46 KG · Wholesale · Trinidad | 110 | 0 | 0 | 0 | 110 | 2011-01 a 2021-10 |  |
| Rice (ordinary, second quality) · 46 KG · Wholesale · Cochabamba City | 163 | 0 | 0 | 0 | 163 | 2008-01 a 2021-10 |  |
| Rice (ordinary, second quality) · 46 KG · Wholesale · La Paz City | 163 | 0 | 0 | 0 | 163 | 2008-01 a 2021-10 |  |
| Rice (ordinary, second quality) · 46 KG · Wholesale · Oruro City | 157 | 0 | 0 | 0 | 157 | 2008-07 a 2021-10 |  |
| Rice (ordinary, second quality) · 46 KG · Wholesale · Santa Cruz City | 159 | 0 | 0 | 0 | 159 | 2008-04 a 2021-10 |  |
| Rice (ordinary, second quality) · 46 KG · Wholesale · Trinidad | 95 | 0 | 0 | 0 | 95 | 2010-04 a 2021-10 |  |
| Rice (white) · KG · Retail · Tarija City | 108 | 0 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Sugar · KG · Retail · Cobija | 60 | 0 | 0 | 2 | 58 | 2015-04 a 2021-05 | mes_repetido (2) |
| Sugar · KG · Retail · Cochabamba City | 136 | 0 | 0 | 0 | 136 | 2009-01 a 2021-05 |  |
| Sugar · KG · Retail · Oruro City | 147 | 0 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Sugar · KG · Retail · Santa Cruz City | 147 | 0 | 0 | 1 | 146 | 2009-01 a 2021-05 | distinto_del_original (1) |
| Sugar · KG · Retail · Sucre | 147 | 0 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Sugar · KG · Retail · Tarija City | 147 | 0 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Sugar · KG · Retail · Trinidad | 147 | 0 | 0 | 0 | 147 | 2009-01 a 2021-05 |  |
| Sugar · Libra · Retail · La Paz City | 82 | 0 | 0 | 0 | 82 | 2009-01 a 2019-03 |  |
| Sugar · Libra · Retail · Potosi | 82 | 0 | 0 | 0 | 82 | 2009-01 a 2019-03 |  |
| Sugar · Pound · Retail · Cobija | 106 | 14 | 0 | 92 | 14 | 2025-08 a 2026-10 | copia_de_otra_serie (91), precios_de_otro_mes (1) |
| Sugar · Pound · Retail · La Paz City | 136 | 0 | 0 | 1 | 135 | 2015-04 a 2026-10 | precios_de_otro_mes (1) |
| Sugar · Pound · Retail · Potosi | 60 | 0 | 0 | 0 | 60 | 2015-04 a 2021-05 |  |
| Sugar · Pound · Retail · Santa Cruz City | 106 | 104 | 0 | 2 | 104 | 2018-01 a 2026-10 | precios_de_otro_mes (2) |
| Sugar · Pound · Retail · Sucre | 106 | 105 | 0 | 1 | 105 | 2018-01 a 2026-10 | precios_de_otro_mes (1) |
| Wheat flour (imported) · 46 KG · Wholesale · Cochabamba City | 169 | 0 | 0 | 0 | 169 | 2008-02 a 2022-06 |  |
| Wheat flour (imported) · 46 KG · Wholesale · La Paz City | 170 | 0 | 0 | 0 | 170 | 2008-01 a 2022-06 |  |
| Wheat flour (imported) · 46 KG · Wholesale · Oruro City | 163 | 0 | 0 | 0 | 163 | 2008-07 a 2022-06 |  |
| Wheat flour (imported) · 46 KG · Wholesale · Santa Cruz City | 164 | 0 | 0 | 0 | 164 | 2008-06 a 2022-06 |  |
| Wheat flour (imported) · 46 KG · Wholesale · Trinidad | 132 | 0 | 0 | 0 | 132 | 2010-04 a 2022-06 |  |
| Wheat flour (local) · 46 KG · Wholesale · Cochabamba City | 169 | 0 | 0 | 0 | 169 | 2008-01 a 2022-06 |  |
| Wheat flour (local) · 46 KG · Wholesale · La Paz City | 170 | 0 | 0 | 0 | 170 | 2008-01 a 2022-06 |  |
| Wheat flour (local) · 46 KG · Wholesale · Santa Cruz City | 163 | 0 | 0 | 0 | 163 | 2008-05 a 2022-06 |  |
| Wheat flour (local) · 46 KG · Wholesale · Trinidad | 127 | 0 | 0 | 0 | 127 | 2010-04 a 2022-06 |  |
| Wheat flour · KG · Retail · Cochabamba City | 214 | 0 | 0 | 1 | 213 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Wheat flour · KG · Retail · La Paz City | 214 | 51 | 0 | 1 | 213 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Wheat flour · KG · Retail · Oruro City | 214 | 0 | 0 | 3 | 211 | 2009-01 a 2026-10 | distinto_del_original (2), precios_de_otro_mes (1) |
| Wheat flour · KG · Retail · Potosi | 108 | 0 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Wheat flour · KG · Retail · Santa Cruz City | 214 | 0 | 0 | 2 | 212 | 2009-01 a 2026-10 | precios_de_otro_mes (2) |
| Wheat flour · KG · Retail · Sucre | 214 | 51 | 0 | 1 | 213 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
| Wheat flour · KG · Retail · Tarija City | 108 | 0 | 0 | 0 | 108 | 2009-01 a 2017-12 |  |
| Wheat flour · KG · Retail · Trinidad | 214 | 0 | 0 | 1 | 213 | 2009-01 a 2026-10 | precios_de_otro_mes (1) |
