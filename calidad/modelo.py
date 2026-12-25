"""Las dos formas de dato que entran y salen del módulo, y las unidades bolivianas."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

# Cuánto trae cada unidad, en su unidad base (kg, l o unidad).
CONTENIDO = {
    "kg": Decimal("1"),
    "libra": Decimal("0.46"),
    "cuartilla": Decimal("2.875"),
    "arroba": Decimal("11.5"),
    "quintal": Decimal("46"),
    "l": Decimal("1"),
    "unidad": Decimal("1"),
    # Cantidades que declaran el INE y la FAO, y que la base del PMA no avisa.
    "3 libras": Decimal("1.38"),
    "media cuartilla": Decimal("1.4375"),
    "400 g": Decimal("0.4"),
    "2 litros": Decimal("2"),
}

# Cómo escribe la fuente cada unidad.
ETIQUETAS = {
    "KG": "kg",
    "Pound": "libra",
    "Libra": "libra",
    "Cuartilla": "cuartilla",
    "11.5 KG": "arroba",
    "46 KG": "quintal",
    "L": "l",
    "Unit": "unidad",
}


@dataclass(frozen=True)
class Dato:
    serie: str  # "producto|unidad|tipo|ciudad", con los textos de la fuente
    producto: str
    ciudad: str
    unidad: str
    tipo: str
    mes: str  # "2018-09"
    precio: Decimal


@dataclass(frozen=True)
class Veredicto:
    serie: str
    mes: str
    estado: str  # "ok", "convertida" o "apartada"
    unidad_real: str
    precio_base: Decimal | None
    motivo: str
    detalle: str
    gemela: str | None


def a_unidad_base(precio: Decimal, unidad: str) -> Decimal:
    """Pasa un precio por arroba, libra, etc. a bolivianos por kg, l o unidad."""
    return (precio / CONTENIDO[unidad]).quantize(Decimal("0.01"), ROUND_HALF_UP)
