# De dónde salen los datos

Cuatro fuentes oficiales, todas públicas y sin clave. Se consultan una vez al día, con un nombre que dice qué
programa es y con pausas entre páginas.

| Fuente | Qué da | Cada cuánto | Desde | Archivo guardado |
|---|---|---|---|---|
| [Base del Programa Mundial de Alimentos](https://data.humdata.org/dataset/wfp-food-prices-for-bolivia-plurinational-state-of), en HDX | Precio al por menor, 20 productos, 9 ciudades | Mes | 2009 | `datos/crudos/pma.csv` |
| [Observatorio Agroambiental y Productivo](https://oap.produccion.gob.bo/) (OAP) | Precio al por menor, 19 productos en El Alto, Cochabamba y Santa Cruz | Día hábil | Dic. 2026 | `datos/crudos/oap.csv` |
| [SIIP](https://siip.produccion.gob.bo/repSIIP2/formSispamDiario.php), Ministerio de Producción | Precio al por mayor, 11 productos, 10 ciudades | Día hábil y promedio del mes | 2019 | `datos/crudos/siip.csv` |
| [Banco Central de Bolivia](https://www.bcb.gob.bo/) | Índice de precios al consumidor del INE | Mes | 2008 | `datos/crudos/bcb.csv` |

Además hay dos archivos que no se actualizan solos:

- **El índice de precios hasta junio de 2026** sale de FAOSTAT, de la FAO. Es el comienzo de `bcb.csv`.
- **`datos/fuente_original.csv`** tiene 131 series con los precios originales y la unidad en que se vende cada producto:
  71 de la [FAO](https://fpma.fao.org/) (FPMA) y 60 del INE, que el SIIP publica desde 2018. Con ellas se encuentran los
  precios que no son los de su mes y se mide si las correcciones aciertan: ver [CALIDAD.md](CALIDAD.md). Llega hasta
  noviembre de 2026: si no se completa a mano, los meses que siguen se revisan solo con las otras reglas.

## Por qué el historial se guarda en el repositorio

El OAP muestra solo los últimos seis días hábiles y el SIIP los del último mes. Lo que no se guarda ese día se
pierde. Por eso `publicar.yml` agrega cada mañana los datos nuevos a `datos/crudos` y deja un commit con la fecha. De
paso queda a la vista cuándo cambió cada número.

## Permisos

| Fuente | Qué dice sobre reutilizar |
|---|---|
| Programa Mundial de Alimentos | Licencia CC BY-IGO: se puede usar citando la fuente |
| FAO (FPMA y FAOSTAT) | Licencia CC BY 4.0: se puede usar citando la fuente |
| OAP y SIIP | «Todos los derechos reservados». No indican una licencia de reutilización |
| Banco Central | «Derechos Reservados». No indica una licencia de reutilización |

Son precios que el Estado publica para que la gente los conozca, y aquí se citan siempre. Aun así, eso no equivale
a un permiso escrito: antes de dar un uso comercial a los datos del OAP o del SIIP hay que pedirlo a
`oap@produccion.gob.bo`. Quitar una fuente es borrar su línea en `FUENTES`, en
`recoleccion/management/commands/recolectar.py`, y su archivo guardado.

## Lo que no se usa, y por qué

- **Supermercados y tiendas en línea.** Las que se revisaron piden captcha, prohíben la lectura automática en sus
  términos o bloquean los programas. No se intentó pasar por encima.
- **Excel del INE.** Su servidor de archivos pide en `robots.txt` que ningún programa lo recorra, y este sistema no baja
  nada de ahí. Al empezar el proyecto se bajaron cinco archivos antes de leer esa regla. Una de esas tablas se consultó
  una vez para reconocer qué producto era cada una de cinco series (el mote, la papa holandesa de Trinidad y la de Santa
  Cruz, la papa imilla negra de Potosí y el arroz de segunda de Trinidad). No está en el repositorio.
- **Dólar oficial.** Estuvo fijo en 6,96 hasta junio de 2026 mientras en la calle se pagaba otra cosa. Mostrarlo al
  lado de los precios llevaría a una conclusión falsa.
- **Índice de precios de la FPMA.** En los últimos meses se separa del que publica el INE.

## Lo que hay que saber al leerlos

- El OAP rotula «La Paz», pero aclara que son precios de El Alto. Aquí figuran como El Alto.
- El OAP y el SIIP son del mismo ministerio y comparten la medición. Que coincidan no prueba que estén bien.
- Del 7 al 10 de diciembre de 2026 el SIIP publicó productos corridos de fila. Esos días están apartados.
