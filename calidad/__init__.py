"""Revisión de los precios de la fuente. Ver docs/CALIDAD.md."""

from calidad.casos import casos_para_la_pagina
from calidad.modelo import Dato, Veredicto
from calidad.revision import revisar

__all__ = ["Dato", "Veredicto", "casos_para_la_pagina", "revisar"]
