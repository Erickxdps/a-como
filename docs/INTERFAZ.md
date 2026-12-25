# La interfaz de «¿A cómo?»

Una sola página que lee `instantanea.json` y responde, en orden: a cómo está hoy cada cosa, su historia mes
a mes, dónde está más barata, cuánto alcanza con Bs 100, cuánto cuesta mi canasta, a cómo está al por mayor,
qué tenía mal la fuente y de dónde salen los datos. No usa frameworks ni compilación: HTML, CSS y módulos
de JavaScript.

## Archivos

| Archivo | Qué hace |
|---|---|
| `web/templates/web/inicio.html` | Los textos fijos y los lugares vacíos. Sin estilos ni scripts adentro, para usar una política de contenido estricta |
| `web/static/web/datos.js` | Lee la instantánea, da formato a números y fechas, busca meses. No dibuja nada |
| `web/static/web/hoy.js` | «Hoy en el mercado»: el titular, la lista de precios y los últimos días por ciudad |
| `web/static/web/canasta.js` | Las cuentas de la canasta y lo que se guarda en el navegador |
| `web/static/web/grafico.js` | El gráfico en SVG: líneas por mes, columnas por día |
| `web/static/web/piezas.js` | Lo que se repite: comparación con otro año, lista de ciudades |
| `web/static/web/mayorista.js` | La sección al por mayor, con su propio producto y ciudad |
| `web/static/web/app.js` | Guarda qué se eligió y vuelve a escribir cada sección |
| `web/static/web/dom.js` | Crea elementos. Todo texto entra como nodo de texto, así un dato nunca se ejecuta como HTML |

El recorrido es siempre el mismo: la persona elige, `elegir()` cambia el estado, `pintar()` escribe las
secciones y la dirección queda como `#pollo-en-la-paz`, que se puede compartir.

## Decisiones de diseño

- **Primero lo de hoy, como se vende.** La libra, las 6 libras, el maple. El precio por kilo va chico. El
  cambio es contra el día más viejo que haya entre 5 y 9 días antes; si no hay ninguno, se dice y no se
  inventa. El cartel amarillo (lo que más subió y lo que más bajó) sale de esa misma cuenta.
- **«Hoy» depende de quién abre.** El sitio es estático: si pasaron más de 4 días desde el último precio, el
  título deja de decir «hoy» y aparece «Último dato: jueves 24 de diciembre».
- **Bolivianos del último mes.** En la historia se puede descontar la inflación: precio × IPC del último mes con
  precios / IPC de aquel mes. Se usa ese mes y no el último del IPC para que el precio actual no cambie. El
  pollo de La Paz costaba Bs 15,39 en octubre de 2020, que son unos Bs 23 de ahora; hoy está a 18,43: subió
  en billetes, bajó en valor.
- **Lo viejo va aparte.** Lo que no tiene precio en seis meses se elige en el grupo «Sin datos recientes en
  La Paz» y no entra en la canasta de ejemplo.
- **La prueba de la limpieza se dibuja.** Dos barras a la misma escala: 1.831 de 12.956 precios comprobables
  con la unidad mal en la base, y ninguno entre los que se publican de esos.
- **El mundo es el mercado.** El precio de mercado va en cartulina fosforescente colgada con ganchos de
  ropa. El precio al por mayor va en cartón de caja, y su gráfico es ocre en vez de azul. Son dos precios
  distintos y se nota antes de leer. Nunca comparten una línea.
- **Lo pintado a mano es poco.** Knewave se usa en títulos y precios. Todo lo demás es Asap. Las dos
  tienen licencia OFL y están alojadas en `fuentes/`.
- **Los huecos se ven.** Un mes sin dato corta la línea y deja una franja. No se promedia ni se une.
- **Se dice de quién es la falta.** «La fuente no trae arroz estaquilla en Cobija» no es lo mismo que «en Santa Cruz lo trae,
  pero todos sus precios son dudosos y los apartamos».
- **Lo viejo se dice.** Si el último dato al por mayor tiene más de 45 días respecto del último día
  general, aparece «Sin datos nuevos desde jun 2026» y no se presenta como precio de hoy.
- **La canasta compara lo mismo con lo mismo.** Si un producto no tiene precio, sale de la suma de ahora
  y también de la de antes, y se nombra. Si se quitara solo de un lado, el cambio sería falso.
- **El color nunca va solo.** Cada subida o bajada lleva flecha y palabra; la ciudad elegida lleva un
  letrero. Los pares de color se midieron: textos con 4,5:1 o más y líneas y barras con 3:1 o más.
- **Día y noche.** `data-theme` en `<html>` manda; si no está, decide el sistema.

## Cómo se dibuja el gráfico

1. `tramos()` recorre los valores y los separa en grupos seguidos con dato y huecos. Cada grupo será una
   línea aparte: por eso la línea no puede cruzar un mes vacío.
2. Dos funciones pasan de datos a pantalla. `x(i)` reparte los meses en el ancho y `y(v)` reparte los
   precios en el alto, desde cero, para no exagerar los cambios.
3. `pasoRedondo()` elige marcas de 1, 2 o 5 por una potencia de diez (10, 20, 30 y no 9,7, 19,4).
4. Con eso se crean los elementos SVG: franjas de huecos, rayas, relleno, línea, anillos y punto.
5. Al tocar se hace la cuenta al revés: de la posición del dedo al mes más cercano, y la etiqueta muestra
   ese precio o «sin dato». El dedo recorre los meses en horizontal y la página se sigue
   bajando en vertical.
6. Se dibuja al ancho real de la pantalla y se redibuja si cambia, así el texto no se encoge.

El gráfico funciona con teclado como un control deslizante (flechas, RePág, AvPág, Inicio y Fin), tiene un
resumen para lectores de pantalla y debajo una tabla con todos los números.

## Dos detalles que suelen preguntar

- **Los meses son enteros** (`año * 12 + mes`). Restar un año es restar 12, y ninguna zona horaria puede
  correr la fecha. Los días se cuentan en UTC.
- **El precio del quintal es exacto.** El dato llega por kilo con cuatro decimales; al multiplicarlo por 46 y
  redondear a centavos sale lo que decía la fuente. Los montos redondos desde Bs 100 van sin «,00».

## Límites

Necesita JavaScript y un servidor (los módulos y `fetch` no funcionan abriendo el archivo con doble clic).
Si el navegador no deja guardar, la canasta funciona igual y la página avisa que se pierde al cerrar.
