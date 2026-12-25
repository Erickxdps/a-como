"""Politica de contenido: la pagina solo puede cargar lo que sale de este mismo servidor."""

BASE = {
    "default-src": "'none'",
    "script-src": "'self'",
    "style-src": "'self'",
    "img-src": "'self' data:",
    "font-src": "'self'",
    "connect-src": "'self'",
    "manifest-src": "'self'",
    "base-uri": "'none'",
    "form-action": "'self'",
    "frame-ancestors": "'none'",
}


def _texto(reglas):
    return "; ".join(f"{k} {v}" for k, v in reglas.items())


ESTRICTA = _texto(BASE)
# La documentacion de la API (Swagger) y el admin de Django escriben estilos dentro de la pagina.
CON_ESTILOS = _texto(BASE | {"style-src": "'self' 'unsafe-inline'"})
# Para el sitio exportado: GitHub Pages no deja mandar encabezados, y en un <meta> `frame-ancestors` no vale.
EN_LA_PAGINA = _texto({k: v for k, v in BASE.items() if k != "frame-ancestors"})


class PoliticaDeContenido:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        suave = request.path == "/api/" or request.path.startswith("/admin/")
        respuesta.headers.setdefault("Content-Security-Policy", CON_ESTILOS if suave else ESTRICTA)
        respuesta.headers.setdefault("Permissions-Policy", "camera=(), geolocation=(), microphone=()")
        return respuesta
