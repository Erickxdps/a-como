# Contrato entre las partes de «¿A cómo?»

«¿A cómo?» es un observatorio de precios de alimentos de Bolivia. Junta datos abiertos, detecta
los errores de la fuente, explica qué corrigió o apartó y muestra a cómo está cada producto en
cada ciudad. Es un proyecto de portafolio: el código tiene que ser corto y poder explicarse en
una entrevista.

## Reglas comunes

- Código, comentarios y textos en español, sin tildes ni eñes en los nombres del código.
- Nunca se inventa un precio. Si un dato es dudoso se aparta y se dice por qué. Lo que falta es
  `null`, nunca un cero ni un promedio.
- Al lado de cada precio se guarda lo que dice la fuente, aunque se corrija o se aparte. Si la fuente cambia un dato
  viejo, queda anotado cuánto decía antes.
- Dinero con `Decimal`, nunca con `float`, salvo al dibujar.
- Python 3.12, Django 5.2 LTS, PostgreSQL 16. Sin dependencias nuevas sin avisar.

## Unidades bolivianas

| Unidad | Equivale a |
|---|---|
| quintal | 46 kg (100 libras) |
| arroba | 11,5 kg (25 libras) |
| cuartilla | 2,875 kg (un cuarto de arroba) |
| libra | 0,46 kg |

La fuente escribe `KG`, `Pound`, `Libra`, `Cuartilla`, `11.5 KG`, `46 KG`, `L` y `Unit`, y a veces
la etiqueta no corresponde al precio. Unidades base del proyecto: `kg`, `l` y `unidad`.

## Las partes

| Parte | Carpetas | Depende de |
|---|---|---|
| Calidad | `calidad/`, `datos/decisiones.json`, `datos/fuente_original.csv` | solo la biblioteca estándar |
| Interfaz | `web/templates/`, `web/static/` | `instantanea.json` |
| Núcleo | `config/`, `precios/`, `recoleccion/`, `api/`, `web/*.py` | las otras dos |

## Módulo `calidad` (Python puro, sin Django)

```python
@dataclass(frozen=True)
class Dato:
    serie: str        # "producto|unidad|tipo|ciudad", con los textos de la fuente
    producto: str     # texto de la fuente: "Noodles (short)"
    ciudad: str       # texto de la fuente: "La Paz City"
    unidad: str       # etiqueta de la fuente: "Pound"
    tipo: str         # "Retail" o "Wholesale"
    mes: str          # "2018-09"
    precio: Decimal

@dataclass(frozen=True)
class Veredicto:
    serie: str
    mes: str
    estado: str                 # "ok", "convertida" o "apartada"
    unidad_real: str            # "kg", "libra", "cuartilla", "arroba", "quintal", "l", "unidad", "3 libras", "400 g"...
    precio_base: Decimal | None # bolivianos por kg, l o unidad; None si se aparto
    motivo: str                 # codigo corto: "", "etiqueta_equivocada", "copia_de_otra_serie", "salto_sin_explicacion"...
    detalle: str                # una frase para una persona
    gemela: str | None          # serie de donde salio el valor copiado, si se sabe
    producto_real: str = ""     # slug del catálogo, si la fuente llama con otro nombre a este producto

def revisar(datos: Iterable[Dato]) -> list[Veredicto]: ...
```

`estado` es "ok" cuando la etiqueta de la fuente era correcta (aunque haya que pasar de libra a
kilo) y "convertida" cuando la etiqueta estaba mal y se uso otra unidad. `revisar` es determinista:
con los mismos datos da siempre lo mismo. Las decisiones sobre unidades y productos van en
`datos/decisiones.json` con su evidencia, no escondidas en el código.

## `instantanea.json`

Es todo lo que necesita la pagina. Django la sirve en `/api/v1/instantanea/` y el sitio estatico
la lleva como archivo. La direccion esta en `<body data-instantanea="...">`.

```json
{
  "version": 1,
  "generado": "2026-12-24",
  "ultimo_mes": "2026-10",
  "fuentes": [{"slug": "pma", "nombre": "...", "url": "...", "licencia": "...", "atribucion": "..."}],
  "ciudades": [{"slug": "la-paz", "nombre": "La Paz", "departamento": "La Paz", "lat": -16.5, "lon": -68.15}],
  "productos": [{"slug": "pollo", "nombre": "Pollo entero", "categoria": "Carnes y huevos", "unidad": "kg", "nota": ""}],
  "series": [{"producto": "pollo", "ciudad": "la-paz", "desde": "2009-01", "precios": [12.9, null, 13.1], "hasta": "2026-10",
              "apartados": 3, "convertidos": 0, "renombrados": 0}],
  "minorista_diario": {}, "mayorista": {},
  "indicadores": {"ipc": null},
  "calidad": {
    "leidos": 0, "publicados": 0, "convertidos": 0, "renombrados": 0, "apartados": 0, "sin_usar": 0,
    "comprobacion": {"comparados": 12956, "mal_en_la_fuente": 1831, "publicados": 12734, "bien_publicados": 12734},
    "casos": [{"titulo": "...", "detalle": "...", "producto": "Fideo corto", "ciudad": "La Paz", "datos": 57,
               "ejemplo": {"meses": ["2018-08", "2018-09"], "fuente": [3.95, 15.8], "otra": [15.59, 15.8],
                           "etiqueta_fuente": "Fideo en La Paz", "etiqueta_otra": "Pollo en Sucre", "marca": "el mismo"}}]
  }
}
```

- `calidad.sin_usar` cuenta los datos que se guardan pero no se publican: mayoristas de esa fuente y
  productos repetidos con otra etiqueta. `leidos` = `publicados` + `apartados` + `sin_usar`.
- `precios` va mes a mes desde `desde`, sin saltarse ninguno; `null` es «no hay dato o se aparto».
- `hasta` es el último mes que trae la fuente, aunque se haya apartado. Si es posterior al último precio, los que siguen
  están apartados. Si se apartó todo, la serie viene igual, con `desde` en `null` y `precios` vacío: así la página no dice
  que la fuente no lo trae.
- `convertidos` (se corrigió la unidad) y `renombrados` (la fuente lo llama con el nombre de otro producto) están dentro de
  `publicados`. Un precio puede contar en los dos.
- `ejemplo.marca` es la palabra que va en las filas que hay que mirar: «el mismo» si los dos números son iguales; cualquier
  otra, si son distintos.
- `calidad.comprobacion` compara la unidad de cada precio con la que declaran el INE y la FAO, en los
  meses en que el número es idéntico y se sabe que es el mismo dato.
- `indicadores.ipc` es el índice de precios al consumidor, no una variación. Puede ser `null`. Tiene la
  forma `{"desde": "2008-01", "valores": [...], "nombre": "...", "fuente": "slug"}`. Un precio de un mes
  viejo en bolivianos del último mes es `precio * ipc[ultimo_mes] / ipc[mes]`.
- Si falta una combinacion de producto y ciudad, la fuente no la trae: la pagina lo dice, no la inventa.

### `minorista_diario` y `mayorista`: precios por día

Las dos tienen la misma forma y las dos pueden ser `null`.

- `minorista_diario` viene del OAP: lo que paga quien compra en el mercado, 19 productos en El Alto,
  Cochabamba y Santa Cruz. **No hay La Paz**: la propia fuente aclara que lo que rotula «La Paz» se mide
  en El Alto. Es otra medición que la mensual del PMA; se pueden mostrar juntas, pero diciendo cuál es
  cuál, y nunca en la misma línea.
- `mayorista` viene del SIIP: lo que paga quien compra por quintal o en gancho para revender, 11
  productos en 10 ciudades. No se compara directamente con los minoristas.

```json
"minorista_diario": {
  "fuente": "oap", "ultimo_dia": "2026-12-24", "leidos": 342, "apartados": 0,
  "productos": [{"slug": "tomate", "nombre": "Tomate", "categoria": "Verduras y frutas", "unidad": "kg",
                 "venta": "libra", "contenido": 0.46, "equivalente": null, "ultimo_dia": "2026-12-24"}],
  "series": [{"producto": "tomate", "ciudad": "el-alto", "desde": null, "meses": [],
              "dias": [["2026-12-23", 6.8913], ["2026-12-24", 6.8913]], "apartados": 0}]
}
```

- `dias` (los de los últimos 31) y `meses` (promedio de cada mes) están en Bs por unidad base, con cuatro
  decimales. El precio de venta es ese valor por `contenido`, redondeado a centavos: 6.8913 × 0,46 = 3,17.
- `equivalente` es el slug del mismo producto en `productos` (la serie mensual), o `null`.
- `minorista_diario.series[].meses` empieza vacío: la fuente no trae promedios. Aparecerán solos cuando
  se junten 8 días buenos en un mes. En `mayorista`, si un mes tiene días apartados y no llega a 8 buenos, queda `null`:
  el promedio de la fuente ya trae sumados los malos, y por eso también se aparta (`promedio_con_dias_malos`).
- `ultimo_dia` del producto puede ser viejo: hay productos que la fuente dejó de actualizar. Se dice.
