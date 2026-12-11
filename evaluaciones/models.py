"""Autoevaluaciones, evaluaciones parciales por semestre y cierre anual del plan."""
from django.conf import settings
from django.db import models

from core.inmutable import Inmutable


class Autoevaluacion(models.Model):
    """Valoración del profesor sobre su semestre. La corrige mientras el plazo esté abierto."""

    plan = models.ForeignKey('planes.Plan', models.PROTECT, related_name='autoevaluaciones')
    semestre = models.ForeignKey('catalogos.Semestre', models.PROTECT, related_name='+')
    valoracion = models.TextField('valoración del semestre')
    dificultades = models.TextField('dificultades', blank=True)
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'autoevaluación'
        verbose_name_plural = 'autoevaluaciones'
        ordering = ['semestre__numero']
        constraints = [
            models.UniqueConstraint(
                fields=['plan', 'semestre'], name='autoevaluacion_unica_por_semestre'
            )
        ]

    def __str__(self):
        return f'Autoevaluación del {self.semestre}'


class Evaluado(Inmutable):
    """Lo común a una evaluación: qué versión se evaluó, por quién, cuándo y con qué resultado."""

    version = models.ForeignKey(
        'planes.VersionPlan', models.PROTECT, related_name='+', verbose_name='versión evaluada'
    )
    resultado = models.ForeignKey(
        'catalogos.ResultadoEvaluacion', models.PROTECT, related_name='+', verbose_name='resultado'
    )
    observaciones = models.TextField('observaciones')
    acuerdos = models.TextField('acuerdos', blank=True)
    # Avance del plan al evaluar: referencia para el evaluador, no decide el resultado.
    avance = models.DecimalField('avance del plan', max_digits=5, decimal_places=1, null=True)
    evaluador = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name='+')
    fecha = models.DateTimeField('fecha', auto_now_add=True)

    class Meta:
        abstract = True


class EvaluacionParcial(Evaluado):
    plan = models.ForeignKey('planes.Plan', models.PROTECT, related_name='evaluaciones')
    semestre = models.ForeignKey('catalogos.Semestre', models.PROTECT, related_name='+')
    fuera_de_plazo = models.BooleanField('fuera de plazo', default=False)

    class Meta:
        verbose_name = 'evaluación parcial'
        verbose_name_plural = 'evaluaciones parciales'
        ordering = ['semestre__numero']
        constraints = [
            models.UniqueConstraint(
                fields=['plan', 'semestre'], name='evaluacion_unica_por_semestre'
            )
        ]

    def __str__(self):
        return f'Evaluación del {self.semestre}: {self.resultado}'


class CierreAnual(Evaluado):
    plan = models.OneToOneField('planes.Plan', models.PROTECT, related_name='cierre')

    class Meta:
        verbose_name = 'cierre anual'
        verbose_name_plural = 'cierres anuales'

    def __str__(self):
        return f'Cierre anual del {self.plan}: {self.resultado}'
