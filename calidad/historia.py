"""Repite la historia mes a mes: ¿cuánto se habría equivocado este programa al llegar cada precio?

Uso: python -m calidad.historia archivo.csv.gz 2010-01 [2026-10]. Tarda unos tres minutos.

Cada mes se revisa con los datos que había hasta entonces y sin la fuente original de ese mes, que llega después.
El resultado se compara con lo que se sabe hoy. Las decisiones escritas son las de hoy: en eso tiene ventaja.
"""

import sys
from collections import Counter
from pathlib import Path

from calidad.informe import leer_csv
from calidad.revision import revisar


def repetir(datos, desde, hasta="9999-12"):
    """Solo mira lo que se vende al por menor.

    Devuelve cuántos precios se publican al llegar, y por qué motivo salen algunos después o se apartan otros de más.
    """
    hoy = {(v.serie, v.mes): v for v in revisar(datos)}
    publicados, salen_despues, de_mas = 0, Counter(), Counter()
    for mes in sorted({d.mes for d in datos if desde <= d.mes <= hasta}):
        for v in revisar([d for d in datos if d.mes <= mes], original_antes_de=mes):
            if v.mes != mes or "|Retail|" not in v.serie:
                continue
            se_sabe_hoy = hoy[v.serie, v.mes]
            if v.estado != "apartada":
                publicados += 1
                salen_despues.update([se_sabe_hoy.motivo] if se_sabe_hoy.estado == "apartada" else [])
            elif se_sabe_hoy.estado != "apartada":
                de_mas[v.motivo] += 1
    return publicados, salen_despues, de_mas


if __name__ == "__main__":
    archivo, *meses = sys.argv[1:]
    publicados, salen_despues, de_mas = repetir(leer_csv(Path(archivo)), *meses)
    print(f"Se publican al llegar: {publicados}")
    print(f"De esos, salen después: {salen_despues.total()} {dict(salen_despues.most_common())}")
    print(f"Se apartan de más al llegar: {de_mas.total()} {dict(de_mas.most_common())}")
