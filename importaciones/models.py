"""Planes superiores importados desde XLSX: contenedor, versiones del archivo y actividades."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class PlanInstitucional(models.Model):
    """Plan superior de un curso para un ámbito (institución, sede, facultad o departamento)."""

    class Ambito(models.TextChoices):
        INSTITUCION = 'institucion', 'Institución'
        SEDE = 'sede', 'Sede'
        FACULTAD = 'facultad', 'Facultad o centro'
        DEPARTAMENTO = 'departamento', 'Departamento'

    curso = models.ForeignKey(
        'catalogos.CursoAcademico', models.PROTECT, related_name='planes_institucionales',
        verbose_name='curso académico',
    )
    ambito = models.CharField('ámbito', max_length=12, choices=Ambito)
    sede = models.ForeignKey('estructura.Sede', models.PROTECT, null=True, blank=True)
    facultad = models.ForeignKey('estructura.Facultad', models.PROTECT, null=True, blank=True)
    departamento = models.ForeignKey(
        'estructura.Departamento', models.PROTECT, null=True, blank=True
    )

    class Meta:
        verbose_name = 'plan institucional'
        verbose_name_plural = 'planes institucionales'
        ordering = ['-curso__inicio', 'ambito', 'pk']
        # Un solo plan superior por curso y unidad, aunque lleguen dos subidas a la vez.
        constraints = [
            models.UniqueConstraint(
                fields=campos, condition=Q(ambito=ambito), name=f'plan_superior_unico_{ambito}',
                violation_error_message='Ya existe el plan superior de ese ámbito para ese curso.',
            )
            for ambito, campos in (
                ('institucion', ['curso']), ('sede', ['curso', 'sede']),
                ('facultad', ['curso', 'facultad']), ('departamento', ['curso', 'departamento']),
            )
        ]

    def __str__(self):
        unidad = self.unidad
        return f'{self.get_ambito_display()}{": " + str(unidad) if unidad else ""} · {self.curso}'

    @property
    def unidad(self):
        """La sede, facultad o departamento que corresponde al ámbito (None si es institución)."""
        return {
            self.Ambito.SEDE: self.sede,
            self.Ambito.FACULTAD: self.facultad,
            self.Ambito.DEPARTAMENTO: self.departamento,
        }.get(self.ambito)

    def clean(self):
        campos = {'sede': self.sede_id, 'facultad': self.facultad_id,
                  'departamento': self.departamento_id}
        esperado = self.ambito if self.ambito != self.Ambito.INSTITUCION else None
        if esperado and not campos[esperado]:
            raise ValidationError({esperado: 'Indique la unidad que corresponde al ámbito.'})
        sobrantes = [campo for campo, valor in campos.items() if valor and campo != esperado]
        if sobrantes:
            raise ValidationError(
                {sobrantes[0]: 'Solo se indica la unidad que corresponde al ámbito.'}
            )


class ArchivoImportado(models.Model):
    """Una versión del archivo subido para un plan: su hash, su estado y las filas leídas."""

    class Estado(models.TextChoices):
        PENDIENTE = 'pendiente', 'Pendiente'
        CONFIRMADO = 'confirmado', 'Confirmado'
        DESCARTADO = 'descartado', 'Descartado'

    plan = models.ForeignKey(PlanInstitucional, models.PROTECT, related_name='archivos')
    version = models.PositiveSmallIntegerField('versión')
    archivo = models.FileField('archivo', upload_to='importaciones/%Y/%m/', blank=True)
    nombre_original = models.CharField('nombre del archivo', max_length=255)
    hash_sha256 = models.CharField('hash SHA-256', max_length=64)
    estado = models.CharField('estado', max_length=10, choices=Estado, default=Estado.PENDIENTE)
    filas = models.JSONField('filas leídas', default=list, blank=True)
    subido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, null=True, related_name='+',
        verbose_name='subido por',
    )
    subido_en = models.DateTimeField('subido', auto_now_add=True)
    confirmado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, null=True, blank=True, related_name='+',
        verbose_name='confirmado por',
    )
    confirmado_en = models.DateTimeField('confirmado', null=True, blank=True)

    class Meta:
        verbose_name = 'archivo importado'
        verbose_name_plural = 'archivos importados'
        ordering = ['-subido_en', '-pk']
        constraints = [
            models.UniqueConstraint(fields=['plan', 'version'], name='archivo_version_unica_por_plan')
        ]

    def __str__(self):
        return f'Versión {self.version} de {self.plan}'


class ActividadInstitucional(models.Model):
    class Semestre(models.TextChoices):
        S1 = 'S1', 'Primer semestre'
        S2 = 'S2', 'Segundo semestre'
        ANUAL = 'Anual', 'Anual'

    plan = models.ForeignKey(PlanInstitucional, models.PROTECT, related_name='actividades')
    codigo = models.CharField('código', max_length=50, help_text='Clave externa del archivo.')
    dimension = models.ForeignKey(
        'catalogos.Dimension', models.PROTECT, verbose_name='dimensión'
    )
    descripcion = models.CharField('actividad', max_length=250)
    indicador = models.CharField(max_length=150, blank=True)
    meta = models.CharField(max_length=100, blank=True)
    responsable = models.CharField(max_length=150, blank=True)
    # Campo de extensión: la ficha no lo exige.
    semestre = models.CharField(max_length=5, choices=Semestre, default=Semestre.ANUAL)
    archivo = models.ForeignKey(
        ArchivoImportado, models.PROTECT, related_name='actividades',
        verbose_name='procedencia',
    )

    class Meta:
        verbose_name = 'actividad institucional'
        verbose_name_plural = 'actividades institucionales'
        ordering = ['plan', 'codigo']
        constraints = [
            models.UniqueConstraint(fields=['plan', 'codigo'], name='actividad_codigo_unico_por_plan')
        ]

    def __str__(self):
        return f'{self.codigo} · {self.descripcion}'
