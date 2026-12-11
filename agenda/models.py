"""Tareas diarias del profesor y evidencias de cumplimiento."""
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone

EXTENSIONES = {'.pdf', '.jpg', '.jpeg', '.png', '.docx', '.xlsx', '.pptx'}
MAX_BYTES = 10 * 1024 * 1024
MAX_HORAS_DIA = Decimal('24')


class TareaDiaria(models.Model):
    """Trabajo de un día: vinculado a una sola actividad del plan, o extraordinario y justificado."""

    plan = models.ForeignKey('planes.Plan', models.PROTECT, related_name='tareas')
    actividad = models.ForeignKey(
        'planes.ActividadPlan', models.PROTECT, null=True, blank=True, related_name='tareas',
        verbose_name='actividad del plan',
        help_text='Vacío si es una tarea extraordinaria.',
    )
    fecha = models.DateField('fecha')
    descripcion = models.CharField('descripción', max_length=250)
    horas = models.DecimalField(
        'horas ejecutadas', max_digits=4, decimal_places=1,
        validators=[MinValueValidator(Decimal('0.1'), 'Las horas deben ser mayores que 0.')],
    )
    resultado = models.TextField('resultado')
    justificacion = models.TextField(
        'justificación', blank=True, help_text='Obligatoria en las tareas extraordinarias.'
    )
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'tarea diaria'
        verbose_name_plural = 'tareas diarias'
        ordering = ['-fecha', '-pk']

    def __str__(self):
        return f'{self.fecha:%d/%m/%Y} · {self.descripcion}'

    @property
    def extraordinaria(self):
        return self.actividad_id is None

    def clean(self):
        errores = {}
        if self.plan_id and self.actividad_id and self.actividad.plan_id != self.plan_id:
            errores['actividad'] = 'La actividad debe ser de este plan.'
        elif self.actividad_id:
            from planes.servicios import actividad_aprobada

            if not actividad_aprobada(self.actividad):
                errores['actividad'] = (
                    'Esta actividad aún no está aprobada: registre la tarea cuando se apruebe la '
                    'modificación del plan.'
                )
        if not self.actividad_id and not self.justificacion.strip():
            errores['justificacion'] = 'Justifique la tarea extraordinaria.'
        if self.fecha and self.plan_id:
            curso = self.plan.curso
            if self.fecha > timezone.localdate():
                errores['fecha'] = 'No puede ser una fecha futura.'
            elif not curso.inicio <= self.fecha <= curso.fin:
                errores['fecha'] = (
                    f'Debe estar entre el {curso.inicio:%d/%m/%Y} y el {curso.fin:%d/%m/%Y}.'
                )
        if self.fecha and self.plan_id and 'fecha' not in errores:
            from evaluaciones.flujo import MENSAJE_EVALUADO, semestre_evaluado

            if semestre_evaluado(self.plan, self.fecha):
                errores['fecha'] = MENSAJE_EVALUADO
        if self.fecha and self.plan_id and self.horas is not None and 'fecha' not in errores:
            otras = (
                TareaDiaria.objects.filter(plan__profesor=self.plan.profesor_id, fecha=self.fecha)
                .exclude(pk=self.pk)
                .aggregate(total=Sum('horas'))['total'] or Decimal('0')
            )
            if otras + self.horas > MAX_HORAS_DIA:
                errores['horas'] = (
                    f'Ese día ya tiene {otras} h registradas; el máximo es {MAX_HORAS_DIA} h.'
                )
        if errores:
            raise ValidationError(errores)


def ruta_evidencia(instancia, nombre):
    """Nombre aleatorio en disco: el original se guarda aparte."""
    return f'evidencias/{timezone.now():%Y/%m}/{uuid4().hex}{Path(nombre).suffix.lower()}'


class Evidencia(models.Model):
    """Fichero que prueba el cumplimiento de una tarea o de una actividad (una de las dos)."""

    tarea = models.ForeignKey(
        TareaDiaria, models.PROTECT, null=True, blank=True, related_name='evidencias'
    )
    actividad = models.ForeignKey(
        'planes.ActividadPlan', models.PROTECT, null=True, blank=True, related_name='evidencias'
    )
    archivo = models.FileField('archivo', upload_to=ruta_evidencia)
    nombre_original = models.CharField('nombre del archivo', max_length=255)
    tamano = models.PositiveIntegerField('tamaño en bytes')
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name='+')
    subida = models.DateTimeField('subida', auto_now_add=True)

    class Meta:
        verbose_name_plural = 'evidencias'
        ordering = ['-subida', '-pk']
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(tarea__isnull=False, actividad__isnull=True)
                    | Q(tarea__isnull=True, actividad__isnull=False)
                ),
                name='evidencia_de_tarea_o_actividad',
                violation_error_message='La evidencia es de una tarea o de una actividad.',
            )
        ]

    def __str__(self):
        return self.nombre_original

    @property
    def plan(self):
        return self.tarea.plan if self.tarea_id else self.actividad.plan
