# ¿A cómo?

Precios de alimentos en diez ciudades de Bolivia: a cómo está hoy en el mercado, cuánto cambió y dónde está más barato. Junta
cuatro fuentes oficiales, revisa cada dato antes de publicarlo y muestra también lo que decidió no publicar.

**Míralo: <https://erickxdps.github.io/a-como/>.** Busca precios nuevos cada mañana.

**Python 3.12 · Django 5.2 · Django REST Framework · PostgreSQL 16 · pytest · GitHub Actions · Docker.** La página es HTML,
CSS y JavaScript sin framework ni compilación.

<p>
  <img src="docs/capturas/hoy.png" alt="En el celular: los precios de hoy en El Alto, con lo que más subió y bajó" height="430">
  <img src="docs/capturas/historia.png" alt="En la computadora: el precio del pollo en La Paz mes a mes desde 2009" height="430">
</p>

## El problema que resuelve

Los precios existen, pero repartidos, y con errores que no se notan. En la base más completa, la del Programa Mundial de
Alimentos, hay papa a Bs 42 «el kilo» que en realidad es el precio de una arroba, ciudades que durante años repiten el
número de otra y un producto que figura como maíz y es mote.

Comparé 12.956 de esos precios con la unidad que declaran el INE y la FAO. **Uno de cada siete tenía mal la unidad (1.831).**
La primera versión de las reglas, escrita sin conocer esa respuesta, publicó 12.019 y acertó la unidad en 11.915: el 99,1%.

Una segunda revisión encontró errores que esa medida no veía, como un mes con los precios del siguiente o productos con el
nombre de otro. Se corrigieron y las pruebas los vigilan.

También repetí la historia mes a mes desde 2010, con las decisiones de hoy pero sin conocer los precios que venían después: de
los 17.879 que habría publicado al llegar, 239 (1,3%) resultaron malos más tarde. El detalle, con lo que todavía no se puede
comprobar, está en [docs/CALIDAD.md](docs/CALIDAD.md).

<img src="docs/capturas/errores.png" alt="La página muestra cuántos precios tenían mal la unidad en la base y los casos más raros" width="700">

## Cómo funciona

```mermaid
flowchart LR
  A["Programa Mundial de Alimentos<br>por mes, desde 2009"] --> R
  B["Observatorio Agroambiental<br>por día, al por menor"] --> R
  C["SIIP<br>por día, al por mayor"] --> R
  D["Banco Central<br>inflación"] --> R
  R["recoleccion/<br>baja y comprueba"] --> Q["calidad/<br>decide qué se publica"]
  Q --> P[("PostgreSQL")]
  P --> API["API REST"]
  P --> W["Página"]
```

1. **Recolectar.** Una orden al día trae las cuatro fuentes. Si una falla, las demás entran igual y queda anotado.
2. **Revisar.** Cada precio sale publicado, corregido de unidad o de nombre, o apartado con su motivo. Al lado queda siempre lo
   que dice la fuente.
3. **Publicar.** La misma información sale por una API y por una página, que también se exporta como archivos sueltos.

## Cómo se corre

Con Docker: copia `.env.ejemplo` a `.env`, pon dos claves y corre `docker compose up --build`. La página queda en
<http://localhost:8000>.

Sin Docker hace falta Python 3.12 y PostgreSQL 16. La base vive dentro de la carpeta y no toca la del sistema:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
export ACOMO_DEBUG=1 PATH="/usr/lib/postgresql/16/bin:$PATH"

initdb -D .postgres -U acomo --auth=trust --encoding=UTF8
pg_ctl -D .postgres -l .postgres/servidor.log -o "-p 5433 -k '$PWD/.postgres' -c listen_addresses=''" -w start
createdb -h "$PWD/.postgres" -p 5433 -U acomo acomo

.venv/bin/python manage.py migrate
.venv/bin/python manage.py recolectar --guardado   # los datos que vienen en el repositorio, sin internet
.venv/bin/python manage.py runserver
```

| Orden | Para qué |
|---|---|
| `manage.py recolectar` | Traer lo nuevo de internet. También por fuente: `recolectar oap` |
| `manage.py exportar_sitio sitio` | Generar la página como archivos, para GitHub Pages |
| `python -m calidad.informe` | Rehacer las cuentas de la revisión de calidad |
| `python -m calidad.historia tests/datos/pma-hasta-2026-10.csv.gz 2010-01` | Repetir la historia mes a mes y contar los errores |
| `pytest` | Correr las pruebas |

Para publicarlo en GitHub Pages, en el repositorio: Settings → Pages → Source: GitHub Actions. Desde ahí
[`publicar.yml`](.github/workflows/publicar.yml) trae los precios y rehace la página cada mañana.

## La API

Es de solo lectura, no pide clave y tiene documentación interactiva en `/api/`.

```text
GET /api/v1/comparar/?producto=pollo                      un producto en todas las ciudades, de barata a cara
GET /api/v1/precios/?producto=papa-imilla&ciudad=oruro    la historia mes a mes, con el cambio en un año
GET /api/v1/mercado/?tipo=minorista&ciudad=el-alto        los precios por día
GET /api/v1/calidad/?motivo=copia_de_otra_serie           lo que se apartó y por qué
GET /api/v1/precios.csv?producto=arroz-de-primera         lo mismo, para Excel
```

## Qué hay para mirar

| Tema | Qué hay | Dónde |
|---|---|---|
| Datos sucios | Reglas para detectar copias, meses cambiados, saltos, unidades y nombres equivocados, con la evidencia de cada decisión | [`calidad/revision.py`](calidad/revision.py), [`datos/decisiones.json`](datos/decisiones.json) |
| SQL | Vista con `DISTINCT ON` y comparación con el año anterior por fecha, funciones de ventana, restricciones que impiden publicar un precio apartado | [`0002_vista_precio_publicado.py`](precios/migrations/0002_vista_precio_publicado.py), [`precios/models.py`](precios/models.py) |
| Fuentes que fallan | Una transacción por fuente, reintentos solo cuando sirven, archivos raros rechazados enteros | [`recoleccion/constancia.py`](recoleccion/constancia.py), [`recoleccion/descarga.py`](recoleccion/descarga.py) |
| API | Filtros, paginación con tope, límite de uso, ETag y esquema OpenAPI | [`api/`](api) |
| Seguridad | Política de contenido estricta, sin scripts de afuera; los textos de las fuentes nunca entran como HTML | [`web/seguridad.py`](web/seguridad.py), [`web/static/web/dom.js`](web/static/web/dom.js) |
| Automatización | Pruebas en cada cambio y publicación diaria que además guarda el historial | [`.github/workflows/`](.github/workflows) |

Para recorrer el código: [docs/GUIA_CODIGO.md](docs/GUIA_CODIGO.md). Para la página: [docs/INTERFAZ.md](docs/INTERFAZ.md).

## Límites

- El precio diario al por menor existe solo para El Alto, Cochabamba y Santa Cruz, y el historial empieza en diciembre de 2026.
- El precio mensual llega con uno o dos meses de atraso, y no todos los productos siguen al día en todas las ciudades.
- Son precios de mercados y ferias, no de supermercados.
- Las fuentes pueden cambiar de forma sin avisar. Cuando pasa, el programa se detiene en esa fuente y conserva lo anterior.
- El contraste con el INE y la FAO llega hasta noviembre de 2026. Los meses que siguen se revisan solo con las otras reglas,
  hasta que se complete `datos/fuente_original.csv` a mano.

## Datos

Los precios son del INE, del Ministerio de Producción, del Banco Central, del Programa Mundial de Alimentos y de la FAO. La
licencia y las condiciones de cada uno están en [docs/FUENTES.md](docs/FUENTES.md). Este proyecto no representa a ninguna de
esas instituciones.
