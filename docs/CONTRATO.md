# Contrato entre las partes de «¿A cómo?»

«¿A cómo?» es un observatorio de precios de alimentos de Bolivia. Junta datos abiertos, detecta
los errores de la fuente, explica qué corrigió o apartó y muestra a cómo está cada producto en
cada ciudad. Es un proyecto de portafolio: el código tiene que ser corto y poder explicarse en
una entrevista.

## Reglas comunes

- Código, comentarios y textos en español, sin tildes ni eñes en los nombres del código.
- Nunca se inventa un precio. Si un dato es dudoso se aparta y se dice por qué. Lo que falta es
  `null`, nunca un cero ni un promedio.
- El valor original de la fuente se guarda siempre, aunque se corrija o se aparte.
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

## Quién escribe qué

| Parte | Carpetas | Depende de |
|---|---|---|
| Calidad | `calidad/`, `tests/test_calidad*.py`, `docs/CALIDAD.md`, `datos/reglas_unidad.json` | solo la biblioteca estándar |
| Interfaz | `web/templates/`, `web/static/`, `docs/INTERFAZ.md` | `instantanea.json` |
| Núcleo | `config/`, `precios/`, `recoleccion/`, `api/`, `web/*.py`, resto de `tests/` y `docs/` | las otras dos |

Nadie edita la carpeta de otro. Los commits los hace solo el núcleo.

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
    unidad_real: str            # "kg", "libra", "cuartilla", "arroba", "quintal", "l", "unidad"
    precio_base: Decimal | None # bolivianos por kg, l o unidad; None si se aparto
    motivo: str                 # codigo corto: "", "etiqueta_equivocada", "copia_de_otra_serie", "salto_sin_explicacion"...
    detalle: str                # una frase para una persona
    gemela: str | None          # serie de donde salio el valor copiado, si se sabe

def revisar(datos: Iterable[Dato]) -> list[Veredicto]: ...
```

`estado` es "ok" cuando la etiqueta de la fuente era correcta (aunque haya que pasar de libra a
kilo) y "convertida" cuando la etiqueta estaba mal y se uso otra unidad. `revisar` es determinista:
con los mismos datos da siempre lo mismo. Las decisiones de una persona sobre unidades van en
`datos/reglas_unidad.json` con su evidencia, no escondidas en el codigo.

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
  "series": [{"producto": "pollo", "ciudad": "la-paz", "desde": "2009-01", "precios": [12.9, null, 13.1], "apartados": 3, "convertidos": 0}],
  "indicadores": {"ipc": null, "dolar": null},
  "calidad": {
    "leidos": 0, "publicados": 0, "convertidos": 0, "apartados": 0,
    "casos": [{"titulo": "...", "detalle": "...", "producto": "Fideo corto", "ciudad": "La Paz", "datos": 57,
               "ejemplo": {"meses": ["2018-08", "2018-09"], "fuente": [3.95, 15.8], "otra": [15.59, 15.8],
                           "etiqueta_fuente": "Fideo en La Paz", "etiqueta_otra": "Pollo en Sucre"}}]
  }
}
```

- `calidad.sin_usar` cuenta los datos que se guardan pero no se publican: mayoristas de esa fuente y
  productos repetidos con otra etiqueta. `leidos` = `publicados` + `apartados` + `sin_usar`.
- `precios` va mes a mes desde `desde`, sin saltarse ninguno; `null` es «no hay dato o se aparto».
- `indicadores.ipc` y `indicadores.dolar` pueden ser `null`: la pagina tiene que verse bien sin ellos.
  Cuando existen tienen la forma `{"desde": "2009-01", "valores": [...], "nombre": "...", "fuente": "slug"}`.
- Puede faltar una combinacion de producto y ciudad: la pagina lo dice, no la inventa.

### `mayorista`: precios diarios al por mayor

Vienen del SIIP (Ministerio de Producción). Son otro precio, no el que paga quien compra por kilo:
nunca se mezclan en la misma línea que los minoristas sin decirlo. Puede ser `null`.

```json
"mayorista": {
  "fuente": "siip",
  "ultimo_dia": "2026-12-18",
  "leidos": 8979, "apartados": 300,
  "productos": [{"slug": "arroz-de-segunda", "nombre": "Arroz de segunda", "categoria": "Arroz", "unidad": "kg",
                 "venta": "quintal de 46 kg", "contenido": 46, "minorista": null, "ultimo_dia": "2026-12-18"}],
  "series": [{"producto": "arroz-de-segunda", "ciudad": "la-paz", "desde": "2019-01", "meses": [5.65, null, 5.7],
              "dias": [["2026-12-17", 10.8], ["2026-12-18", 10.8]], "apartados": 1}]
}
```

- `meses` (promedio del mes) y `dias` (días con dato de los últimos 31) están en Bs por unidad base.
  El precio de la unidad de venta es ese valor por `contenido`.
- `minorista` es el slug del producto equivalente en `productos`, o `null` si no son lo mismo.
- `ultimo_dia` del producto puede ser viejo: hay productos que la fuente dejó de actualizar. Se dice.
- El Alto está en `ciudades` y solo tiene precios mayoristas.
