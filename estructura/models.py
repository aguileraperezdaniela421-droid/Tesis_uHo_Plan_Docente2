"""Estructura organizativa: Sede -> Facultad (o centro) -> Departamento, y sus jefaturas."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower

from core.nombres import NombreUnicoMixin

from core.vigencia import VigenciaQuerySet


class Unidad(models.Model):
    nombre = models.CharField('nombre', max_length=150)
    activo = models.BooleanField('activo', default=True)

    class Meta:
        abstract = True
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Sede(NombreUnicoMixin, Unidad):
    ambito_nombre = ()
    mensaje_nombre = 'Ya existe una sede con ese nombre.'

    class Meta(Unidad.Meta):
        constraints = [
            models.UniqueConstraint(
                Lower('nombre'),
                name='sede_nombre_unico',
                violation_error_message='Ya existe una sede con ese nombre.',
            )
        ]


class Facultad(NombreUnicoMixin, Unidad):
    ambito_nombre = ('sede',)
    mensaje_nombre = 'Esa sede ya tiene una facultad o centro con ese nombre.'

    class Tipo(models.TextChoices):
        FACULTAD = 'facultad', 'Facultad'
        CENTRO = 'centro', 'Centro'

    sede = models.ForeignKey(Sede, models.PROTECT, related_name='facultades')
    tipo = models.CharField('tipo', max_length=10, choices=Tipo, default=Tipo.FACULTAD)

    class Meta(Unidad.Meta):
        verbose_name_plural = 'facultades'
        constraints = [
            models.UniqueConstraint(
                Lower('nombre'),
                'sede',
                name='facultad_nombre_unico_por_sede',
                violation_error_message='Esa sede ya tiene una facultad o centro con ese nombre.',
            )
        ]

    def responsable_en(self, fecha=None):
        """Usuario que responde por la facultad en una fecha (hoy por defecto), o None."""
        return _responsable(self.responsables, fecha)


def _responsable(cargos, fecha):
    cargo = cargos.vigentes(fecha).filter(usuario__is_active=True).select_related('usuario').first()
    return cargo.usuario if cargo else None


class Departamento(NombreUnicoMixin, Unidad):
    ambito_nombre = ('facultad',)
    mensaje_nombre = 'Esa facultad ya tiene un departamento con ese nombre.'

    facultad = models.ForeignKey(Facultad, models.PROTECT, related_name='departamentos')

    class Meta(Unidad.Meta):
        constraints = [
            models.UniqueConstraint(
                Lower('nombre'),
                'facultad',
                name='departamento_nombre_unico_por_facultad',
                violation_error_message='Esa facultad ya tiene un departamento con ese nombre.',
            )
        ]

    def jefe_en(self, fecha=None):
        """Usuario que dirige el departamento en una fecha (hoy por defecto), o None."""
        return _responsable(self.jefaturas, fecha)


class Cargo(models.Model):
    """Dirección de una unidad durante un período (ambas fechas incluidas).

    Cada subclase define `usuario` y la unidad indicada en `campo_unidad`.
    """

    campo_unidad = ''
    nombre_cargo = ''

    desde = models.DateField('vigente desde')
    hasta = models.DateField(
        'vigente hasta', null=True, blank=True, help_text='Dejar vacío si no tiene fecha de fin.'
    )

    objects = VigenciaQuerySet.as_manager()

    class Meta:
        abstract = True

    def __str__(self):
        return f'{self.nombre_titular} ({getattr(self, self.campo_unidad)})'

    @property
    def nombre_titular(self):
        return self.usuario.get_full_name() or self.usuario.get_username()

    def clean(self):
        unidad_id = getattr(self, f'{self.campo_unidad}_id')
        if not unidad_id or not self.desde:
            return
        # Una unidad solo puede tener un titular a la vez.
        otros = type(self).objects.filter(**{f'{self.campo_unidad}_id': unidad_id})
        otros = otros.exclude(pk=self.pk).filter(Q(hasta__isnull=True) | Q(hasta__gte=self.desde))
        if self.hasta:
            otros = otros.filter(desde__lte=self.hasta)
        choque = otros.select_related('usuario').first()
        if choque:
            raise ValidationError(
                f'El período coincide con la {self.nombre_cargo} de {choque.nombre_titular}. '
                'Cierre o ajuste primero ese período.'
            )


def _restricciones(prefijo, unidad):
    return [
        models.CheckConstraint(
            condition=Q(hasta__isnull=True) | Q(hasta__gte=F('desde')),
            name=f'{prefijo}_fechas_en_orden',
            violation_error_message='La fecha final no puede ser anterior a la inicial.',
        ),
        models.UniqueConstraint(
            fields=[unidad],
            condition=Q(hasta__isnull=True),
            name=f'{prefijo}_una_sin_fecha_final',
            violation_error_message='Ya hay un nombramiento sin fecha final.',
        ),
    ]


class Jefatura(Cargo):
    campo_unidad = 'departamento'
    nombre_cargo = 'jefatura'

    departamento = models.ForeignKey(Departamento, models.PROTECT, related_name='jefaturas')
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name='jefaturas', verbose_name='jefe'
    )

    class Meta:
        ordering = ['departamento__nombre', '-desde']
        constraints = _restricciones('jefatura', 'departamento')


class ResponsableFacultad(Cargo):
    """Aprueba y evalúa los planes de los jefes de departamento de la facultad."""

    campo_unidad = 'facultad'
    nombre_cargo = 'responsabilidad'

    facultad = models.ForeignKey(
        Facultad, models.PROTECT, related_name='responsables', verbose_name='facultad o centro'
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        models.PROTECT,
        related_name='facultades_a_cargo',
        verbose_name='responsable',
    )

    class Meta:
        verbose_name = 'responsable de facultad'
        verbose_name_plural = 'responsables de facultad'
        ordering = ['facultad__nombre', '-desde']
        constraints = _restricciones('responsable_facultad', 'facultad')


class ResponsableSede(Cargo):
    """Aprueba y evalúa los planes de los responsables de facultad de la sede."""

    campo_unidad = 'sede'
    nombre_cargo = 'responsabilidad'

    sede = models.ForeignKey(Sede, models.PROTECT, related_name='responsables')
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        models.PROTECT,
        related_name='sedes_a_cargo',
        verbose_name='responsable',
    )

    class Meta:
        verbose_name = 'responsable de sede'
        verbose_name_plural = 'responsables de sede'
        ordering = ['sede__nombre', '-desde']
        constraints = _restricciones('responsable_sede', 'sede')
