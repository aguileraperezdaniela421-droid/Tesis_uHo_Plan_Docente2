"""Avances declarados por el profesor en las actividades de su plan."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from core.inmutable import Inmutable


class AvanceActividad(Inmutable):
    """Estado de una actividad en una fecha. Una corrección es un registro nuevo."""

    class Estado(models.TextChoices):
        NO_INICIADA = 'no_iniciada', 'No iniciada'
        EN_PROCESO = 'en_proceso', 'En proceso'
        CUMPLIDA = 'cumplida', 'Cumplida'

    actividad = models.ForeignKey(
        'planes.ActividadPlan', models.PROTECT, related_name='avances'
    )
    fecha = models.DateField('fecha')
    estado = models.CharField('estado', max_length=12, choices=Estado)
    cantidad = models.DecimalField(
        'cantidad lograda', max_digits=8, decimal_places=1, null=True, blank=True,
        validators=[MinValueValidator(0, 'La cantidad no puede ser negativa.')],
    )
    # Meta que regía al registrar el avance: cambiarla después no reescribe este porcentaje.
    meta_cantidad = models.DecimalField(
        'cantidad meta vigente', max_digits=8, decimal_places=1, null=True, blank=True,
        editable=False,
    )
    comentario = models.TextField('comentario')
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name='+')
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'avance de actividad'
        verbose_name_plural = 'avances de actividades'
        ordering = ['-fecha', '-creado', '-pk']

    def __str__(self):
        return f'{self.fecha:%d/%m/%Y} · {self.get_estado_display()}'

    def save(self, *args, **kwargs):
        if self._state.adding and self.actividad_id:
            from planes.servicios import meta_aprobada

            self.meta_cantidad = meta_aprobada(self.actividad)
        super().save(*args, **kwargs)

    def clean(self):
        from planes.servicios import actividad_aprobada, meta_aprobada

        errores = {}
        if self.actividad_id and not actividad_aprobada(self.actividad):
            errores['actividad'] = (
                'Esta actividad aún no está aprobada: registre su avance cuando se apruebe la '
                'modificación del plan.'
            )
        if self.fecha and self.actividad_id:
            curso = self.actividad.plan.curso
            if self.fecha > timezone.localdate():
                errores['fecha'] = 'No puede ser una fecha futura.'
            elif not curso.inicio <= self.fecha <= curso.fin:
                errores['fecha'] = (
                    f'Debe estar entre el {curso.inicio:%d/%m/%Y} y el {curso.fin:%d/%m/%Y}.'
                )
        if self.fecha and self.actividad_id and 'fecha' not in errores:
            from evaluaciones.flujo import MENSAJE_EVALUADO, semestre_evaluado

            if semestre_evaluado(self.actividad.plan, self.fecha):
                errores['fecha'] = MENSAJE_EVALUADO
        meta = meta_aprobada(self.actividad) if self.actividad_id else None
        if meta is not None:
            if self.cantidad is None:
                errores['cantidad'] = 'Indique la cantidad lograda.'
            elif self.cantidad >= meta and self.estado != self.Estado.CUMPLIDA:
                errores['estado'] = 'Si alcanzó la meta, el estado es Cumplida.'
            elif self.cantidad < meta and self.estado == self.Estado.CUMPLIDA:
                errores['estado'] = (
                    f'Para marcarla como Cumplida, la cantidad debe llegar a la meta '
                    f'({meta.normalize():f}).'
                )
        if errores:
            raise ValidationError(errores)
