# Guía del código

Para leerlo en una hora. Conviene ir en este orden, que es el camino de un precio desde la fuente hasta la pantalla.

## 1. Las carpetas

| Carpeta | De qué se ocupa |
|---|---|
| `datos/` | El catálogo (ciudades, productos y fuentes), las decisiones escritas, la fuente original y los datos guardados |
| `recoleccion/` | Baja cada fuente, comprueba que tenga la forma esperada y la guarda |
| `calidad/` | Decide qué se publica. No sabe nada de Django ni de la base |
| `precios/` | Las tablas, sus restricciones y la vista SQL |
| `api/` | La API y el archivo único que lee la página |
| `web/` | La página, la política de contenido y la exportación a archivos |
| `tests/` | Las pruebas |

## 2. El camino de un precio

**`manage.py recolectar`** recorre las fuentes: `pma`, `siip`, `oap` y `bcb`
([recolectar.py](../recoleccion/management/commands/recolectar.py)). Las cuatro tienen las mismas tres funciones:

- `traer()` baja los datos y devuelve bytes.
- `guardar()` los lee, los revisa y los mete en la base.
- `copia()` devuelve lo que se deja en `datos/crudos`.

**[constancia.py](../recoleccion/constancia.py)** envuelve a todas. Anota el intento, calcula la huella SHA-256 de lo que llegó
junto con las reglas (las decisiones y el código de `calidad/`) y, si es la misma de la última vez, no hace nada. Si cambió el
dato o cambió una regla, llama a `guardar()` dentro de una transacción: o entra todo o no entra nada. Cualquier error queda
escrito en la tabla `Recoleccion`, y también lo que tiene que mirar una persona: un producto que no llegó, una serie nueva o una
unidad que puede haber cambiado.

**[descarga.py](../recoleccion/descarga.py)** baja con un tope de 25 MB, se identifica con su nombre y reintenta solo los errores
pasajeros (429 y 5xx). Un 403 no se reintenta: si el sitio dice que no, es no.

**[pma.py](../recoleccion/pma.py)** lee la base mensual y conserva lo que la fuente deja de mostrar. **[siip.py](../recoleccion/siip.py)** y **[oap.py](../recoleccion/oap.py)** leen
las diarias y comparten [mercado.py](../recoleccion/mercado.py), que suma lo nuevo a lo que ya había.
**[bcb.py](../recoleccion/bcb.py)** lee la inflación y controla cada mes con la variación que publica la misma tabla.

## 3. Cómo decide la revisión de calidad

En **[calidad/revision.py](../calidad/revision.py)** hay seis reglas en orden. Lo que aparta una ya no lo mira la siguiente.

1. **Decisiones escritas.** Cada unidad o producto cambiado está en `datos/decisiones.json` con sus meses y su evidencia. Guarda
   también dos precios de ese día: si la fuente los cambia, la decisión deja de valer.
2. **Fuente original.** El INE o la FAO publicaron otro número para ese mes. Si le pasa a la mayoría de los precios de una
   ciudad, sale el mes entero en esa ciudad.
3. **Mes repetido.** Casi todos los precios de una ciudad son idénticos a los del mes anterior. Se queda el mes que confirma la
   fuente original; si no se sabe, salen los dos.
4. **Copia.** Dos ciudades con el mismo número, centavos incluidos, en 20 meses o más. Se aparta la que empezó después.
5. **Salto suelto.** El precio se dispara, vuelve a su nivel y ninguna otra ciudad se movió. Si otra se movió igual, es un alza real.
6. **Otro nivel.** El precio casi se duplica, o cae casi a la mitad, y se queda ahí. Es lo que pasa cuando la fuente cambia una
   unidad sin avisar. Espera a que lo confirme la fuente original o una decisión.

La entrada es una lista de `Dato` y la salida una lista de `Veredicto`, uno por dato. Como no toca la base ni internet, se
prueba con el archivo real en segundos.

**[calidad/historia.py](../calidad/historia.py)** repite la historia mes a mes, sin conocer el futuro, y cuenta cuánto se habría
equivocado al llegar cada precio.

**[calidad/diarios.py](../calidad/diarios.py)** hace lo mismo con los precios por día, comparándolos con los meses o los días
cercanos. **[calidad/oficial.py](../calidad/oficial.py)** compara con la fuente original: sirve a la regla 2 y mide si las
correcciones de unidad aciertan.

## 4. La base

En **[precios/models.py](../precios/models.py)**:

- `Serie` es un producto en una ciudad tal como lo separa la fuente, con su etiqueta de unidad original.
- `Precio` guarda dos números: `precio_fuente`, que es lo que dice la fuente, y `precio_base`, que es lo publicado por kilo,
  litro o unidad. `producto_real` se llena solo si la fuente lo llama con el nombre de otro.
- `CambioDeFuente` anota cuánto decía antes un precio que la fuente corrigió.
- `ProductoDeMercado` y `PrecioDeMercado` son lo mismo para las fuentes diarias.

La regla más importante está en la base y no en Python: un `CheckConstraint` impide que un precio apartado tenga precio
publicado. Aunque alguien cambie el código, PostgreSQL lo rechaza.

La vista **[precio_publicado](../precios/migrations/0002_vista_precio_publicado.py)** deja un solo precio por producto, ciudad y mes.
A veces la fuente trae el mismo producto dos veces; `DISTINCT ON` se queda con el que vino bien etiquetado. El precio de hace un
año se busca por fecha, no contando doce filas hacia atrás, porque hay meses sin dato.

## 5. La salida

- **[api/views.py](../api/views.py)**: listas con filtros, la comparación entre ciudades con `RANK()` y el CSV, que se manda por
  partes para no cargar todo en memoria.
- **[api/instantanea.py](../api/instantanea.py)**: un solo JSON con todo lo que usa la página. Lleva un ETag, así el navegador no lo
  vuelve a bajar si no cambió. Su forma está en [CONTRATO.md](CONTRATO.md).
- **[exportar_sitio.py](../web/management/commands/exportar_sitio.py)**: escribe la página y ese JSON en una carpeta. Es la misma
  página que sirve Django, por eso puede vivir en GitHub Pages sin servidor.

## 6. Las pruebas

Usan PostgreSQL de verdad, porque la vista y las restricciones no existen en SQLite. Ninguna sale a internet: la función que baja
se reemplaza por una con datos fijos.

Las de calidad usan una copia fija de los datos (`tests/datos/`), porque los de `datos/crudos` cambian cada día.

Tres clases que conviene mirar:

- Las que **quitan una regla a propósito** y comprueban que el resultado empeora (`test_sin_la_regla_de_copia_se_publican_copias`).
  Prueban que la regla sirve, no solo que corre.
- Las que **comparan con otra fuente** (`test_calidad_mayorista.py` y `test_calidad_oficial.py`).
- Las que **simulan los meses que vienen** (`test_si_la_fuente_corrige_todas_las_etiquetas_no_se_publica_ni_un_precio_falso`).

## 7. Cambios que es fácil hacer

| Quiero | Dónde |
|---|---|
| Agregar un producto del SIIP | Una línea en `datos/catalogo.json`, con su código y su unidad |
| Corregir una unidad o el nombre de un producto | Una entrada en `datos/decisiones.json`, con sus meses, su evidencia y dos precios vistos |
| Dar por buena un alza grande que quedó apartada | El número que publicó el INE, en `datos/fuente_original.csv` |
| Agregar una fuente | Un módulo con `traer`, `guardar` y `copia`, su ficha en el catálogo y su nombre en `FUENTES` |
| Cambiar cuán estricta es una regla | Las constantes al principio de `calidad/revision.py` o `calidad/diarios.py` |
