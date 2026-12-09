"""Estructura organizativa: Sede -> Facultad (o centro) -> Departamento, y sus jefaturas."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone


class Unidad(models.Model):
    nombre = models.CharField('nombre', max_length=150)
    activo = models.BooleanField('activo', default=True)

    class Meta:
        abstract = True
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Sede(Unidad):
    class Meta(Unidad.Meta):
        constraints = [
            models.UniqueConstraint(
                Lower('nombre'),
                name='sede_nombre_unico',
                violation_error_message='Ya existe una sede con ese nombre.',
            )
        ]


class Facultad(Unidad):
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


class Departamento(Unidad):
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
        jefatura = (
            self.jefaturas.vigentes(fecha).filter(usuario__is_active=True)
            .select_related('usuario').first()
        )
        return jefatura.usuario if jefatura else None


class JefaturaQuerySet(models.QuerySet):
    def vigentes(self, fecha=None):
        fecha = fecha or timezone.localdate()
        return self.filter(Q(hasta__isnull=True) | Q(hasta__gte=fecha), desde__lte=fecha)


class Jefatura(models.Model):
    """Período durante el cual una persona dirige un departamento (ambas fechas incluidas)."""

    departamento = models.ForeignKey(Departamento, models.PROTECT, related_name='jefaturas')
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name='jefaturas', verbose_name='jefe'
    )
    desde = models.DateField('vigente desde')
    hasta = models.DateField(
        'vigente hasta', null=True, blank=True, help_text='Dejar vacío si no tiene fecha de fin.'
    )

    objects = JefaturaQuerySet.as_manager()

    class Meta:
        ordering = ['departamento__nombre', '-desde']
        constraints = [
            models.CheckConstraint(
                condition=Q(hasta__isnull=True) | Q(hasta__gte=F('desde')),
                name='jefatura_fechas_en_orden',
                violation_error_message='La fecha final no puede ser anterior a la inicial.',
            ),
            models.UniqueConstraint(
                fields=['departamento'],
                condition=Q(hasta__isnull=True),
                name='jefatura_una_sin_fecha_final',
                violation_error_message='El departamento ya tiene una jefatura sin fecha final.',
            ),
        ]

    def __str__(self):
        return f'{self.nombre_jefe} ({self.departamento})'

    @property
    def nombre_jefe(self):
        return self.usuario.get_full_name() or self.usuario.get_username()

    def clean(self):
        if not self.departamento_id or not self.desde:
            return
        # Un departamento solo puede tener un jefe a la vez.
        otras = Jefatura.objects.filter(departamento_id=self.departamento_id).exclude(pk=self.pk)
        otras = otras.filter(Q(hasta__isnull=True) | Q(hasta__gte=self.desde))
        if self.hasta:
            otras = otras.filter(desde__lte=self.hasta)
        choque = otras.select_related('usuario').first()
        if choque:
            raise ValidationError(
                f'El período coincide con la jefatura de {choque.nombre_jefe}. '
                'Cierre o ajuste primero ese período.'
            )
