"""Que se guarda: al lado del numero de la fuente va el que se publica, y por que."""

from django.db import models
from django.db.models import Q


class Fuente(models.Model):
    slug = models.SlugField(unique=True)
    nombre = models.CharField(max_length=160)
    url = models.URLField(max_length=300)
    licencia = models.CharField(max_length=80)
    atribucion = models.CharField(max_length=300)

    class Meta:
        ordering = ["slug"]

    def __str__(self):
        return self.nombre


class Ciudad(models.Model):
    slug = models.SlugField(unique=True)
    nombre = models.CharField(max_length=60)
    departamento = models.CharField(max_length=40)
    latitud = models.DecimalField(max_digits=8, decimal_places=5)
    longitud = models.DecimalField(max_digits=8, decimal_places=5)
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["orden"]
        verbose_name_plural = "ciudades"

    def __str__(self):
        return self.nombre


class Producto(models.Model):
    class Unidad(models.TextChoices):
        KILO = "kg", "kilo"
        LITRO = "l", "litro"
        UNIDAD = "unidad", "unidad"

    slug = models.SlugField(unique=True)
    nombre = models.CharField(max_length=80)
    categoria = models.CharField(max_length=40)
    unidad = models.CharField(max_length=6, choices=Unidad)
    nota = models.CharField(max_length=300, blank=True)
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["orden"]

    def __str__(self):
        return self.nombre


class Serie(models.Model):
    """Un producto en una ciudad, tal como lo separa la fuente (con su propia etiqueta de unidad)."""

    fuente = models.ForeignKey(Fuente, on_delete=models.PROTECT, related_name="series")
    clave = models.CharField(max_length=160)
    nombre_fuente = models.CharField(max_length=120)
    unidad_fuente = models.CharField(max_length=20)
    minorista = models.BooleanField()
    ciudad = models.ForeignKey(Ciudad, on_delete=models.PROTECT, related_name="series")
    producto = models.ForeignKey(
        Producto, on_delete=models.PROTECT, related_name="series", null=True, blank=True,
        help_text="Vacio: se guarda, pero no se publica.",
    )

    class Meta:
        ordering = ["clave"]
        constraints = [models.UniqueConstraint(fields=["fuente", "clave"], name="serie_unica_por_fuente")]

    def __str__(self):
        return self.clave


class Recoleccion(models.Model):
    """Cada intento de traer datos, haya salido bien o mal."""

    class Estado(models.TextChoices):
        EN_CURSO = "en_curso", "en curso"
        BIEN = "bien", "bien"
        SIN_CAMBIOS = "sin_cambios", "sin cambios"
        FALLO = "fallo", "falló"

    fuente = models.ForeignKey(Fuente, on_delete=models.PROTECT, related_name="recolecciones")
    estado = models.CharField(max_length=12, choices=Estado, default=Estado.EN_CURSO)
    inicio = models.DateTimeField(auto_now_add=True)
    fin = models.DateTimeField(null=True, blank=True)
    huella = models.CharField(max_length=64, blank=True, help_text="SHA-256 de lo que trajo la fuente y de las reglas.")
    leidos = models.PositiveIntegerField(default=0)
    nuevos = models.PositiveIntegerField(default=0)
    cambiados = models.PositiveIntegerField(default=0)
    mensaje = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-inicio"]
        verbose_name_plural = "recolecciones"

    def __str__(self):
        return f"{self.fuente.slug} {self.inicio:%Y-%m-%d %H:%M} {self.estado}"


class Precio(models.Model):
    class Estado(models.TextChoices):
        OK = "ok", "tal como vino"
        CONVERTIDA = "convertida", "unidad corregida"
        APARTADA = "apartada", "apartado"

    serie = models.ForeignKey(Serie, on_delete=models.CASCADE, related_name="precios")
    mes = models.DateField(help_text="Primer dia del mes.")
    precio_fuente = models.DecimalField(max_digits=12, decimal_places=4)
    precio_base = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True, help_text="Bs por kilo, litro o unidad."
    )
    estado = models.CharField(max_length=10, choices=Estado, default=Estado.OK)
    unidad_real = models.CharField(max_length=20, blank=True)
    producto_real = models.ForeignKey(
        Producto, on_delete=models.PROTECT, null=True, blank=True, related_name="+",
        help_text="Solo si la fuente lo llama con el nombre de otro producto.",
    )
    motivo = models.CharField(max_length=40, blank=True)
    detalle = models.CharField(max_length=400, blank=True)
    gemela = models.ForeignKey(Serie, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    recoleccion = models.ForeignKey(Recoleccion, on_delete=models.PROTECT, related_name="precios")

    class Meta:
        ordering = ["mes"]
        constraints = [
            models.UniqueConstraint(fields=["serie", "mes"], name="un_precio_por_serie_y_mes"),
            models.CheckConstraint(condition=Q(precio_fuente__gt=0), name="precio_fuente_positivo"),
            models.CheckConstraint(
                condition=(Q(estado="apartada") & Q(precio_base__isnull=True))
                | (~Q(estado="apartada") & Q(precio_base__isnull=False)),
                name="apartado_no_se_publica",
            ),
        ]
        indexes = [
            models.Index(fields=["mes"], name="precio_por_mes"),
            models.Index(fields=["motivo"], name="precio_con_motivo", condition=~Q(motivo="")),
        ]

    def __str__(self):
        return f"{self.serie} {self.mes:%Y-%m}"


class ProductoDeMercado(models.Model):
    """Lo que publican por dia el SIIP (al por mayor) y el OAP (al por menor), como se vende en el mercado."""

    class Tipo(models.TextChoices):
        MAYORISTA = "mayorista", "al por mayor"
        MINORISTA = "minorista", "al por menor"

    tipo = models.CharField(max_length=9, choices=Tipo)
    slug = models.SlugField()
    nombre = models.CharField(max_length=80)
    categoria = models.CharField(max_length=40)
    unidad = models.CharField(max_length=6, choices=Producto.Unidad)
    venta = models.CharField(max_length=30, help_text="Como se vende: quintal de 46 kg, 6 libras, maple de 30...")
    contenido = models.DecimalField(max_digits=7, decimal_places=3, help_text="Kilos, litros o unidades que trae.")
    equivalente = models.ForeignKey(
        Producto, on_delete=models.SET_NULL, null=True, blank=True, related_name="en_el_mercado",
        help_text="El mismo producto en la serie mensual, si existe.",
    )
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["tipo", "orden"]
        verbose_name_plural = "productos de mercado"
        constraints = [models.UniqueConstraint(fields=["tipo", "slug"], name="producto_unico_por_tipo")]

    def __str__(self):
        return f"{self.nombre} ({self.get_tipo_display()})"


class PrecioDeMercado(models.Model):
    class Periodo(models.TextChoices):
        DIA = "dia", "día"
        MES = "mes", "promedio del mes"

    producto = models.ForeignKey(ProductoDeMercado, on_delete=models.CASCADE, related_name="precios")
    ciudad = models.ForeignKey(Ciudad, on_delete=models.PROTECT, related_name="de_mercado")
    periodo = models.CharField(max_length=3, choices=Periodo)
    fecha = models.DateField(help_text="El dia, o el primer dia del mes.")
    precio_venta = models.DecimalField(max_digits=12, decimal_places=4, help_text="Tal como lo publica la fuente.")
    precio_base = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True, help_text="Bs por kilo, litro o unidad."
    )
    motivo = models.CharField(max_length=40, blank=True, help_text="Por que se aparto. Vacio: se publica.")
    recoleccion = models.ForeignKey(Recoleccion, on_delete=models.PROTECT, related_name="de_mercado")

    class Meta:
        ordering = ["fecha"]
        verbose_name_plural = "precios de mercado"
        constraints = [
            models.UniqueConstraint(fields=["producto", "ciudad", "periodo", "fecha"], name="un_precio_por_fecha"),
            models.CheckConstraint(condition=Q(precio_venta__gt=0), name="precio_venta_positivo"),
            models.CheckConstraint(
                condition=(Q(motivo="") & Q(precio_base__isnull=False)) | (~Q(motivo="") & Q(precio_base__isnull=True)),
                name="de_mercado_apartado_no_se_publica",
            ),
        ]
        indexes = [models.Index(fields=["periodo", "fecha"], name="de_mercado_por_fecha")]

    def __str__(self):
        return f"{self.producto} {self.ciudad} {self.fecha}"


class CambioDeFuente(models.Model):
    """La fuente corrigio un dato viejo: se guarda cuanto decia antes."""

    precio = models.ForeignKey(Precio, on_delete=models.CASCADE, related_name="cambios")
    recoleccion = models.ForeignKey(Recoleccion, on_delete=models.PROTECT, related_name="cambios")
    antes = models.DecimalField(max_digits=12, decimal_places=4)
    despues = models.DecimalField(max_digits=12, decimal_places=4)

    class Meta:
        ordering = ["-recoleccion_id"]
        verbose_name_plural = "cambios de la fuente"


class Indicador(models.Model):
    """Series que ayudan a leer los precios: por ahora, la inflacion."""

    slug = models.SlugField(unique=True)
    nombre = models.CharField(max_length=120)
    fuente = models.ForeignKey(Fuente, on_delete=models.PROTECT, related_name="indicadores")

    class Meta:
        verbose_name_plural = "indicadores"

    def __str__(self):
        return self.nombre


class ValorIndicador(models.Model):
    indicador = models.ForeignKey(Indicador, on_delete=models.CASCADE, related_name="valores")
    fecha = models.DateField()
    valor = models.DecimalField(max_digits=14, decimal_places=6)

    class Meta:
        ordering = ["fecha"]
        constraints = [models.UniqueConstraint(fields=["indicador", "fecha"], name="un_valor_por_fecha")]


class PrecioPublicado(models.Model):
    """Vista SQL: un solo precio por producto, ciudad y mes (ver la migracion 0002)."""

    id = models.BigIntegerField(primary_key=True)
    producto = models.ForeignKey(Producto, on_delete=models.DO_NOTHING, related_name="+", db_constraint=False)
    ciudad = models.ForeignKey(Ciudad, on_delete=models.DO_NOTHING, related_name="+", db_constraint=False)
    mes = models.DateField()
    precio = models.DecimalField(max_digits=12, decimal_places=4)
    estado = models.CharField(max_length=10)
    hace_un_anio = models.DecimalField(max_digits=12, decimal_places=4, null=True)

    class Meta:
        managed = False
        db_table = "precio_publicado"
        ordering = ["producto_id", "ciudad_id", "mes"]
