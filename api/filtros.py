from datetime import datetime

import django_filters as filtros
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.forms import CharField

from precios.models import Precio, PrecioDeMercado, PrecioPublicado, ProductoDeMercado


class CampoMes(CharField):
    """Acepta 2026-10 y lo vuelve el primer dia de ese mes."""

    def clean(self, value):
        texto = super().clean(value)
        if not texto:
            return None
        try:
            if len(texto) != 7:
                raise ValueError
            return datetime.strptime(texto, "%Y-%m").date()
        except ValueError:
            raise ValidationError("Escribe el mes como 2026-10.") from None


class FiltroMes(filtros.Filter):
    field_class = CampoMes


class FiltroPrecios(filtros.FilterSet):
    producto = filtros.CharFilter("producto__slug", label="Producto, por ejemplo pollo")
    ciudad = filtros.CharFilter("ciudad__slug", label="Ciudad, por ejemplo la-paz")
    desde = FiltroMes("mes", "gte", label="Primer mes, como 2020-01")
    hasta = FiltroMes("mes", "lte", label="Último mes, como 2026-10")

    class Meta:
        model = PrecioPublicado
        fields = []


class FiltroCalidad(filtros.FilterSet):
    producto = filtros.CharFilter(method="por_producto", label="Producto, por ejemplo pollo")
    ciudad = filtros.CharFilter("serie__ciudad__slug", label="Ciudad, por ejemplo la-paz")
    estado = filtros.ChoiceFilter(choices=Precio.Estado.choices, label="ok, aquí, es solo un cambio de nombre")
    motivo = filtros.CharFilter("motivo")

    class Meta:
        model = Precio
        fields = []

    def por_producto(self, queryset, name, value):
        """Con el nombre de la fuente o con el que de verdad le toca."""
        return queryset.filter(Q(serie__producto__slug=value) | Q(producto_real__slug=value))


class FiltroMercado(filtros.FilterSet):
    tipo = filtros.ChoiceFilter("producto__tipo", choices=ProductoDeMercado.Tipo.choices, label="minorista o mayorista")
    producto = filtros.CharFilter("producto__slug", label="Producto, por ejemplo tomate")
    ciudad = filtros.CharFilter("ciudad__slug", label="Ciudad, por ejemplo el-alto")
    periodo = filtros.ChoiceFilter(choices=PrecioDeMercado.Periodo.choices, label="dia, o mes para el promedio")
    desde = filtros.DateFilter("fecha", "gte", label="Fecha, como 2026-12-01")
    hasta = filtros.DateFilter("fecha", "lte", label="Fecha, como 2026-12-18")
    apartados = filtros.BooleanFilter("motivo", method="ver_apartados", label="true para ver solo lo que se apartó")

    class Meta:
        model = PrecioDeMercado
        fields = []

    def filter_queryset(self, queryset):
        apartados = self.form.cleaned_data.get("apartados")
        queryset = queryset.exclude(motivo="") if apartados else queryset.filter(motivo="")
        return super().filter_queryset(queryset)

    def ver_apartados(self, queryset, name, value):
        return queryset  # ya se resolvio arriba, porque sin el filtro tambien hay que ocultarlos
