from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerSplitView

from . import views

urlpatterns = [
    path("v1/ciudades/", views.Ciudades.as_view(), name="ciudades"),
    path("v1/productos/", views.Productos.as_view(), name="productos"),
    path("v1/precios/", views.Precios.as_view(), name="precios"),
    path("v1/precios.csv", views.precios_csv, name="precios-csv"),
    path("v1/comparar/", views.Comparar.as_view(), name="comparar"),
    path("v1/productos-mayoristas/", views.ProductosMayoristas.as_view(), name="productos-mayoristas"),
    path("v1/mayorista/", views.Mayorista.as_view(), name="mayorista"),
    path("v1/calidad/", views.Calidad.as_view(), name="calidad"),
    path("v1/recolecciones/", views.Recolecciones.as_view(), name="recolecciones"),
    path("v1/instantanea/", views.instantanea, name="instantanea"),
    path("esquema/", SpectacularAPIView.as_view(), name="esquema"),
    path("", SpectacularSwaggerSplitView.as_view(url_name="esquema"), name="api"),
]
