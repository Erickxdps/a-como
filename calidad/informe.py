"""Cuentas de la revision, para docs/CALIDAD.md. Uso: python -m calidad.informe [archivo.csv o .csv.gz]"""

import csv
import gzip
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from calidad.modelo import Dato
from calidad.revision import revisar

CSV_FUENTE = Path(__file__).resolve().parent.parent / "datos" / "crudos" / "pma.csv"


def leer_csv(archivo: Path = CSV_FUENTE) -> list[Dato]:
    abrir = gzip.open if archivo.suffix == ".gz" else open
    with abrir(archivo, "rt", encoding="utf-8", newline="") as f:
        return [
            Dato(
                serie="|".join((r["commodity"], r["unit"], r["pricetype"], r["market"])),
                producto=r["commodity"],
                ciudad=r["market"],
                unidad=r["unit"],
                tipo=r["pricetype"],
                mes=r["date"][:7],
                precio=Decimal(r["price"]),
            )
            for r in csv.DictReader(f)
        ]


def tabla_por_serie(veredictos) -> list[str]:
    cuentas, motivos, publicados = defaultdict(Counter), defaultdict(Counter), defaultdict(list)
    for v in veredictos:
        cuentas[v.serie][v.estado] += 1
        cuentas[v.serie]["otro_nombre"] += v.estado != "apartada" and bool(v.producto_real)
        if v.estado == "apartada":
            motivos[v.serie][v.motivo] += 1
        else:
            publicados[v.serie].append(v.mes)
    filas = ["| Serie de la fuente | Leídos | Con otra unidad | Con otro nombre | Apartados | Publicados "
             "| Tramo publicado | Por qué se apartó |", "|---|---:|---:|---:|---:|---:|---|---|"]
    for serie, c in cuentas.items():
        meses = publicados[serie]
        filas.append(
            f"| {serie.replace('|', ' · ')} | {c['ok'] + c['convertida'] + c['apartada']} | {c['convertida']} "
            f"| {c['otro_nombre']} | {c['apartada']} | {len(meses)} | {f'{meses[0]} a {meses[-1]}' if meses else 'nada'} "
            f"| {', '.join(f'{m} ({n})' for m, n in motivos[serie].most_common())} |")
    return filas


if __name__ == "__main__":
    veredictos = revisar(leer_csv(*map(Path, sys.argv[1:2])))
    estados = Counter(v.estado for v in veredictos)
    print("leidos", len(veredictos), dict(estados), file=sys.stderr)
    print(Counter(v.motivo for v in veredictos if v.estado == "apartada"), file=sys.stderr)
    print("\n".join(tabla_por_serie(veredictos)))
