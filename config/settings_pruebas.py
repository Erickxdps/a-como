"""Los mismos ajustes, sin tener que escribir variables de entorno para correr pytest."""

import os

os.environ.setdefault("ACOMO_DEBUG", "1")

from .settings import *  # noqa: E402, F403

STATIC_ROOT = None  # en las pruebas no se juntan los estaticos
