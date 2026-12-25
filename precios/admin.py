from django.contrib import admin

from . import models


class SoloLectura(admin.ModelAdmin):
    """Los precios se cambian corrigiendo la regla o la fuente, no a mano."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.Precio)
class PrecioAdmin(SoloLectura):
    list_display = ["serie", "mes", "precio_fuente", "precio_base", "producto_real", "estado", "motivo"]
    list_filter = ["estado", "motivo", "serie__ciudad", "serie__producto"]
    search_fields = ["serie__clave"]
    date_hierarchy = "mes"
    list_select_related = ["serie", "producto_real"]


@admin.register(models.Recoleccion)
class RecoleccionAdmin(SoloLectura):
    list_display = ["fuente", "estado", "inicio", "leidos", "nuevos", "cambiados", "mensaje"]
    list_filter = ["estado", "fuente"]


@admin.register(models.CambioDeFuente)
class CambioAdmin(SoloLectura):
    list_display = ["precio", "antes", "despues", "recoleccion"]
    list_select_related = ["precio__serie", "recoleccion__fuente"]


@admin.register(models.Serie)
class SerieAdmin(SoloLectura):
    list_display = ["clave", "ciudad", "producto", "unidad_fuente", "minorista"]
    list_filter = ["minorista", "ciudad", "producto"]
    search_fields = ["clave"]


@admin.register(models.PrecioDeMercado)
class PrecioDeMercadoAdmin(SoloLectura):
    list_display = ["producto", "ciudad", "periodo", "fecha", "precio_venta", "precio_base", "motivo"]
    list_filter = ["producto__tipo", "periodo", "motivo", "ciudad"]
    date_hierarchy = "fecha"
    list_select_related = ["producto", "ciudad"]


admin.site.register([models.Fuente, models.Ciudad, models.Producto, models.ProductoDeMercado, models.Indicador])
admin.site.site_header = "¿A cómo? - datos"
