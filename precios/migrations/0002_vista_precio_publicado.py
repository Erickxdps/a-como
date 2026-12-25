"""La vista decide que se publica cuando la fuente trae el mismo producto con dos etiquetas de unidad.

- El producto es el que dice la fuente, salvo que la revision haya encontrado que era otro.
- DISTINCT ON deja una fila por producto, ciudad y mes: primero la que vino bien etiquetada.
- El precio de hace un anio se busca por fecha y no con LAG(12), porque hay meses sin dato:
  LAG contaria filas y compararia con el mes equivocado.
"""

from django.db import migrations

CREAR = """
CREATE VIEW precio_publicado AS
WITH elegido AS (
    SELECT DISTINCT ON (r.producto_id, s.ciudad_id, p.mes)
           p.id, r.producto_id, s.ciudad_id, p.mes, p.precio_base AS precio, p.estado
    FROM precios_precio p
    JOIN precios_serie s ON s.id = p.serie_id
    CROSS JOIN LATERAL (SELECT COALESCE(p.producto_real_id, s.producto_id) AS producto_id) r
    WHERE s.minorista AND r.producto_id IS NOT NULL AND p.precio_base IS NOT NULL
    ORDER BY r.producto_id, s.ciudad_id, p.mes, (p.estado = 'ok') DESC, s.clave
)
SELECT e.id, e.producto_id, e.ciudad_id, e.mes, e.precio, e.estado, a.precio AS hace_un_anio
FROM elegido e
LEFT JOIN elegido a
       ON a.producto_id = e.producto_id
      AND a.ciudad_id = e.ciudad_id
      AND a.mes = (e.mes - INTERVAL '1 year')::date
"""


class Migration(migrations.Migration):
    dependencies = [("precios", "0001_inicial")]
    operations = [migrations.RunSQL(CREAR, "DROP VIEW precio_publicado")]
