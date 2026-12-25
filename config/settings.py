"""Configuracion. Todo lo que cambia entre la laptop y un servidor entra por variables ACOMO_*."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def si(nombre, defecto=False):
    return os.environ.get(nombre, "1" if defecto else "0") == "1"


DEBUG = si("ACOMO_DEBUG")
SECRET_KEY = os.environ.get("ACOMO_CLAVE", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("Falta ACOMO_CLAVE. En la laptop usa ACOMO_DEBUG=1.")
    SECRET_KEY = "solo-para-desarrollo-en-la-laptop"  # noqa: S105 (con DEBUG apagado se exige una propia)

# localhost siempre entra: por ahi pregunta el contenedor si la pagina sigue viva
ALLOWED_HOSTS = [h for h in os.environ.get("ACOMO_HOSTS", "").split(",") if h] + ["localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in ALLOWED_HOSTS if not h.startswith(("localhost", "127."))]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "precios",
    "recoleccion",
    "api",
    "web",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "web.seguridad.PoliticaDeContenido",
    "django.middleware.gzip.GZipMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("ACOMO_BD", "acomo"),
        "USER": os.environ.get("ACOMO_BD_USUARIO", "acomo"),
        "PASSWORD": os.environ.get("ACOMO_BD_CLAVE", ""),
        "HOST": os.environ.get("ACOMO_BD_HOST", str(BASE_DIR / ".postgres")),
        "PORT": os.environ.get("ACOMO_BD_PUERTO", "5433"),
        "CONN_MAX_AGE": 60,
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "es"
TIME_ZONE = "America/La_Paz"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/estaticos/"
STATIC_ROOT = BASE_DIR / "estaticos"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if si("ACOMO_ESTATICOS_CON_HUELLA")
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS": "api.paginacion.Paginas",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": os.environ.get("ACOMO_LIMITE_API", "120/min")},
    # Cuantos servidores propios hay delante. Sin decirlo, cualquiera esquiva el limite inventando una cabecera.
    "NUM_PROXIES": int(os.environ.get("ACOMO_PROXIES", "0")),
    "UNAUTHENTICATED_USER": None,
}
SPECTACULAR_SETTINGS = {
    "TITLE": "API de ¿A cómo?",
    "DESCRIPTION": "Precios de alimentos en ciudades de Bolivia, con los datos dudosos señalados.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
}

URL_CODIGO = os.environ.get("ACOMO_URL_CODIGO", "")

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = si("ACOMO_HTTPS", True)
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = si("ACOMO_HTTPS", True)
    SECURE_HSTS_SECONDS = 3600 if si("ACOMO_HTTPS", True) else 0

# Los subdominios y la lista de precarga dependen de quien administre el dominio, no de esta pagina.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    "loggers": {"acomo": {"handlers": ["consola"], "level": "INFO"}},
}
