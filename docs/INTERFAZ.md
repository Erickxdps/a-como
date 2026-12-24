# La interfaz de «¿A cómo?»

Una sola página que lee `instantanea.json` y responde, en orden: a cómo está un producto, a cómo está
al por mayor, dónde está más barato, cuánto alcanza con Bs 100, cuánto cuesta mi canasta, qué tenía mal
la fuente y de dónde salen los datos. No usa frameworks ni compilación: HTML, CSS y módulos de JavaScript.

## Archivos

| Archivo | Qué hace |
|---|---|
| `web/templates/web/inicio.html` | Los textos fijos y los lugares vacíos. Sin estilos ni scripts adentro, para usar una política de contenido estricta |
| `web/static/web/datos.js` | Lee la instantánea, da formato a números y fechas, busca meses. No dibuja nada |
| `web/static/web/canasta.js` | Las cuentas de la canasta y lo que se guarda en el navegador |
| `web/static/web/grafico.js` | El gráfico en SVG: líneas por mes, columnas por día |
| `web/static/web/piezas.js` | Lo que se repite: comparación con otro año, lista de ciudades |
| `web/static/web/mayorista.js` | La sección al por mayor, con su propio producto y ciudad |
| `web/static/web/app.js` | Guarda qué se eligió y vuelve a escribir cada sección |
| `web/static/web/dom.js` | Crea elementos. Todo texto entra como nodo de texto, así un dato nunca se ejecuta como HTML |

El recorrido es siempre el mismo: la persona elige, `elegir()` cambia el estado, `pintar()` escribe las
secciones y la dirección queda como `#pollo-en-la-paz`, que se puede compartir.

## Decisiones de diseño

- **El mundo es el mercado.** El precio de mercado va en cartulina fosforescente colgada con ganchos de
  ropa. El precio al por mayor va en cartón de caja, y su gráfico es ocre en vez de azul. Son dos precios
  distintos y se nota antes de leer. Nunca comparten una línea.
- **Lo pintado a mano es poco.** Knewave se usa en títulos y precios. Todo lo demás es Asap. Las dos
  tienen licencia OFL y están alojadas en `fuentes/`.
- **Los huecos se ven.** Un mes sin dato corta la línea y deja una franja. No se promedia ni se une.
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
- **El quintal se muestra sin centavos.** El dato llega por kilo y con dos decimales. Al multiplicarlo por
  46 el error puede pasar de 20 centavos, así que mostrarlos sería fingir una precisión que no hay.

## Límites

Necesita JavaScript y un servidor (los módulos y `fetch` no funcionan abriendo el archivo con doble clic).
Si el navegador no deja guardar, la canasta funciona igual y la página avisa que se pierde al cerrar.
