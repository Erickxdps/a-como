from rest_framework import serializers

from precios.models import (
    Ciudad,
    Precio,
    PrecioDeMercado,
    PrecioPublicado,
    Producto,
    ProductoDeMercado,
    Recoleccion,
)


class MesField(serializers.DateField):
    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m", **kwargs)


def variacion(ahora, antes):
    """Cambio en porcentaje con un decimal, o None si no hay con que comparar."""
    return None if not antes else round(float((ahora / antes - 1) * 100), 1)


class CiudadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ciudad
        fields = ["slug", "nombre", "departamento", "latitud", "longitud"]


class ProductoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Producto
        fields = ["slug", "nombre", "categoria", "unidad", "nota"]


class PrecioSerializer(serializers.ModelSerializer):
    producto = serializers.SlugField(source="producto.slug")
    ciudad = serializers.SlugField(source="ciudad.slug")
    mes = MesField()
    precio = serializers.DecimalField(max_digits=12, decimal_places=2)
    unidad = serializers.CharField(source="producto.unidad")
    unidad_corregida = serializers.SerializerMethodField()
    variacion_anual = serializers.SerializerMethodField(help_text="Porcentaje contra el mismo mes del año anterior.")

    class Meta:
        model = PrecioPublicado
        fields = ["producto", "ciudad", "mes", "precio", "unidad", "variacion_anual", "unidad_corregida"]

    def get_unidad_corregida(self, p) -> bool:
        return p.estado == Precio.Estado.CONVERTIDA

    def get_variacion_anual(self, p) -> float | None:
        return variacion(p.precio, p.hace_un_anio)


class ProductoDeMercadoSerializer(serializers.ModelSerializer):
    equivalente = serializers.SlugField(
        source="equivalente.slug", default=None, allow_null=True, help_text="El mismo producto en /productos/."
    )

    class Meta:
        model = ProductoDeMercado
        fields = ["tipo", "slug", "nombre", "categoria", "unidad", "venta", "contenido", "equivalente"]


class PrecioDeMercadoSerializer(serializers.ModelSerializer):
    tipo = serializers.CharField(source="producto.tipo")
    producto = serializers.SlugField(source="producto.slug")
    ciudad = serializers.SlugField(source="ciudad.slug")
    venta = serializers.CharField(source="producto.venta")
    unidad = serializers.CharField(source="producto.unidad")
    precio_venta = serializers.DecimalField(max_digits=12, decimal_places=2)
    precio = serializers.DecimalField(
        source="precio_base", max_digits=12, decimal_places=2, allow_null=True, help_text="Bs por `unidad`."
    )

    class Meta:
        model = PrecioDeMercado
        fields = ["tipo", "producto", "ciudad", "periodo", "fecha", "precio", "unidad", "precio_venta", "venta", "motivo"]


class PuestoSerializer(serializers.Serializer):
    puesto = serializers.IntegerField()
    ciudad = serializers.SlugField(source="ciudad.slug")
    nombre = serializers.CharField(source="ciudad.nombre")
    precio = serializers.DecimalField(max_digits=12, decimal_places=2)
    sobre_la_mas_barata = serializers.SerializerMethodField(help_text="Porcentaje sobre el precio más bajo.")

    def get_sobre_la_mas_barata(self, p) -> float | None:
        return variacion(p.precio, p.minimo)


class ComparacionSerializer(serializers.Serializer):
    producto = serializers.SlugField()
    unidad = serializers.CharField()
    mes = serializers.CharField()
    ciudades = PuestoSerializer(many=True)


class DatoSenaladoSerializer(serializers.ModelSerializer):
    producto = serializers.CharField(source="serie.nombre_fuente")
    ciudad = serializers.SlugField(source="serie.ciudad.slug")
    unidad_fuente = serializers.CharField(source="serie.unidad_fuente")
    producto_real = serializers.SlugField(
        source="producto_real.slug", default=None, allow_null=True,
        help_text="Con qué producto se publica, si la fuente lo llama con el nombre de otro.",
    )
    mes = MesField()
    copiado_de = serializers.CharField(source="gemela.clave", default=None, allow_null=True)

    class Meta:
        model = Precio
        fields = ["producto", "ciudad", "mes", "precio_fuente", "unidad_fuente", "estado", "unidad_real",
                  "producto_real", "precio_base", "motivo", "detalle", "copiado_de"]


class RecoleccionSerializer(serializers.ModelSerializer):
    fuente = serializers.SlugField(source="fuente.slug")

    class Meta:
        model = Recoleccion
        fields = ["fuente", "estado", "inicio", "fin", "leidos", "nuevos", "cambiados"]
