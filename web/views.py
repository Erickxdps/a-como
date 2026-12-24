from django.conf import settings
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_safe

from precios.models import Recoleccion


@require_safe
def inicio(request):
    return render(request, "web/inicio.html", {
        "url_instantanea": reverse("instantanea"), "url_api": reverse("api"), "url_codigo": settings.URL_CODIGO,
    })


@require_safe
def salud(request):
    """Para el servidor: responde 503 si la base no contesta."""
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        ultima = Recoleccion.objects.values("estado", "fin").first()
    except DatabaseError:
        return JsonResponse({"base": False}, status=503)
    return JsonResponse({"base": True, "ultima_recoleccion": ultima})
