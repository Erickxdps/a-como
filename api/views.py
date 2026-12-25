import csv
import json

from django.core.cache import cache
from django.db.models import F, Max, Min, Window
from django.db.models.functions import Rank
from django.http import HttpResponse, StreamingHttpResponse
from django.utils.cache import patch_cache_control
from django.views.decorators.http import condition, require_safe
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from precios.models import (
    Ciudad,
    Precio,
    PrecioDeMercado,
    PrecioPublicado,
    Producto,
    ProductoDeMercado,
    Recoleccion,
)

from . import serializers as s
from .filtros import CampoMes, FiltroCalidad, FiltroMercado, FiltroPrecios
from .instantanea import armar

PUBLICADOS = PrecioPublicado.objects.select_related("producto", "ciudad").order_by(
    "producto__orden", "ciudad__orden", "mes"
)


class Ciudades(generics.ListAPIView):
    """Las ciudades con precios."""

    queryset = Ciudad.objects.all()
    serializer_class = s.CiudadSerializer
    pagination_class = None
    filter_backends = []


class Productos(generics.ListAPIView):
    """Los productos y la unidad en la que se publica su precio."""

    queryset = Producto.objects.all()
    serializer_class = s.ProductoSerializer
    pagination_class = None
    filter_backends = []


class Precios(generics.ListAPIView):
    """Precio mensual en bolivianos por producto y ciudad."""

    queryset = PUBLICADOS
    serializer_class = s.PrecioSerializer
    filterset_class = FiltroPrecios


class Comparar(APIView):
    """Un producto en todas las ciudades, de la más barata a la más cara."""

    @extend_schema(
        parameters=[
            OpenApiParameter("producto", str, required=True, description="Por ejemplo pollo"),
            OpenApiParameter("mes", str, description="Como 2026-10. Sin mes, el último con datos."),
        ],
        responses=s.ComparacionSerializer,
    )
    def get(self, request):
        slug = request.query_params.get("producto", "")
        if not slug:
            raise ValidationError({"producto": "Falta el producto, por ejemplo ?producto=pollo"})
        producto = Producto.objects.filter(slug=slug).first() if "\x00" not in slug else None
        if producto is None:
            raise NotFound("No existe ese producto. La lista está en /api/v1/productos/")
        precios = PUBLICADOS.filter(producto=producto)
        if texto := request.query_params.get("mes"):
            try:
                mes = CampoMes().clean(texto)
            except Exception:
                raise ValidationError({"mes": "Escribe el mes como 2026-10."}) from None
        else:
            mes = precios.aggregate(m=Max("mes"))["m"]
        filas = precios.filter(mes=mes).annotate(
            puesto=Window(Rank(), order_by=F("precio").asc()), minimo=Window(Min("precio"))
        ).order_by("puesto", "ciudad__orden")
        return Response(
            s.ComparacionSerializer(
                {"producto": slug, "unidad": producto.unidad, "mes": f"{mes:%Y-%m}" if mes else "", "ciudades": filas}
            ).data
        )


class ProductosDeMercado(generics.ListAPIView):
    """Los productos con precio por día, al por menor y al por mayor, y cómo se venden."""

    queryset = ProductoDeMercado.objects.select_related("equivalente")
    serializer_class = s.ProductoDeMercadoSerializer
    pagination_class = None
    filter_backends = []


class Mercado(generics.ListAPIView):
    """Precios por día (y promedio de cada mes, si la fuente lo trae), del más nuevo al más viejo."""

    queryset = PrecioDeMercado.objects.select_related("producto", "ciudad").order_by(
        "-fecha", "producto__tipo", "producto__orden", "ciudad__orden", "periodo"
    )
    serializer_class = s.PrecioDeMercadoSerializer
    filterset_class = FiltroMercado


class Calidad(generics.ListAPIView):
    """Los datos corregidos, renombrados o apartados, con lo que decía la fuente y el motivo."""

    queryset = (
        Precio.objects.exclude(motivo="")
        .select_related("serie__ciudad", "producto_real", "gemela").order_by("serie__clave", "mes")
    )
    serializer_class = s.DatoSenaladoSerializer
    filterset_class = FiltroCalidad


class Recolecciones(generics.ListAPIView):
    """Las veces que se buscaron datos nuevos y cómo salió cada una."""

    queryset = Recoleccion.objects.select_related("fuente")
    serializer_class = s.RecoleccionSerializer
    filter_backends = []


def version_de_los_datos(request=None):
    rec = Recoleccion.objects.filter(estado=Recoleccion.Estado.BIEN).order_by("-id").values_list("id", "fin").first()
    return f'"{rec[0]}-{rec[1]:%Y%m%d%H%M%S}"' if rec and rec[1] else '"vacio"'


def texto_instantanea():
    clave = f"instantanea:{version_de_los_datos()}"
    texto = cache.get(clave)
    if texto is None:
        texto = json.dumps(armar(), ensure_ascii=False, separators=(",", ":"))
        cache.set(clave, texto, 3600)
    return texto


@require_safe
@condition(etag_func=version_de_los_datos)
def instantanea(request):
    respuesta = HttpResponse(texto_instantanea(), content_type="application/json; charset=utf-8")
    patch_cache_control(respuesta, public=True, max_age=300)
    return respuesta


class _Eco:
    def write(self, texto):
        return texto


class PreciosCSV(generics.GenericAPIView):
    """Los mismos filtros de /precios/, en CSV y sin paginar."""

    queryset = PUBLICADOS
    filterset_class = FiltroPrecios
    pagination_class = None

    def perform_content_negotiation(self, request, force=False):
        return super().perform_content_negotiation(request, force=True)  # sirve aunque pidan solo text/csv

    @extend_schema(responses={(200, "text/csv"): str})
    def get(self, request):
        precios, salida = self.filter_queryset(self.get_queryset()), csv.writer(_Eco())

        def filas():
            yield "\ufeff" + salida.writerow(["producto", "ciudad", "mes", "precio_bs", "unidad", "unidad_corregida"])
            for p in precios.iterator(chunk_size=2000):
                yield salida.writerow([p.producto.nombre, p.ciudad.nombre, f"{p.mes:%Y-%m}", f"{p.precio:.2f}",
                                       p.producto.unidad, "si" if p.estado == Precio.Estado.CONVERTIDA else "no"])

        respuesta = StreamingHttpResponse(filas(), content_type="text/csv; charset=utf-8")
        respuesta["Content-Disposition"] = 'attachment; filename="a-como-precios.csv"'
        return respuesta
