"""Revisión de los precios de la fuente. Ver docs/CALIDAD.md."""

from calidad.casos import casos_para_la_pagina
from calidad.modelo import Dato, Veredicto
from calidad.revision import POR_REVISAR, revisar

__all__ = ["POR_REVISAR", "Dato", "Veredicto", "casos_para_la_pagina", "revisar"]
