"""Planes anuales individuales y sus actividades."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Plan(models.Model):
    class Estado(models.TextChoices):
        BORRADOR = 'borrador', 'Borrador'
        REVISION = 'revision', 'En revisión'
        APROBADO = 'aprobado', 'Aprobado'
        DEVUELTO = 'devuelto', 'Devuelto'

    EDITABLES = (Estado.BORRADOR, Estado.DEVUELTO)

    profesor = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name='planes')
    curso = models.ForeignKey(
        'catalogos.CursoAcademico', models.PROTECT, related_name='planes',
        verbose_name='curso académico',
    )
    # Se guarda el departamento que tenía al crear el plan, aunque luego cambie.
    departamento = models.ForeignKey(
        'estructura.Departamento', models.PROTECT, related_name='planes'
    )
    estado = models.CharField('estado', max_length=10, choices=Estado, default=Estado.BORRADOR)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'planes'
        ordering = ['-curso__inicio']
        constraints = [
            models.UniqueConstraint(
                fields=['profesor', 'curso'],
                name='plan_unico_por_profesor_y_curso',
                violation_error_message='Ya tiene un plan para ese curso.',
            )
        ]

    def __str__(self):
        return f'Plan {self.curso} de {self.profesor.nombre_visible}'

    @property
    def editable(self):
        return self.estado in self.EDITABLES


class ActividadPlan(models.Model):
    plan = models.ForeignKey(Plan, models.PROTECT, related_name='actividades')
    dimension = models.ForeignKey(
        'catalogos.Dimension', models.PROTECT, verbose_name='dimensión'
    )
    tipo = models.ForeignKey(
        'catalogos.TipoActividad', models.PROTECT, null=True, blank=True,
        verbose_name='tipo de actividad',
    )
    descripcion = models.CharField('descripción', max_length=250)
    objetivo = models.TextField('objetivo', blank=True)
    # Vacío solo en actividades copiadas de una plantilla, hasta que el profesor lo complete.
    resultado_previsto = models.TextField('resultado previsto', blank=True)
    indicador = models.ForeignKey(
        'catalogos.Indicador', models.PROTECT, null=True, blank=True,
        verbose_name='indicador del catálogo',
    )
    indicador_texto = models.CharField('otro indicador', max_length=150, blank=True)
    meta = models.CharField(
        'meta', max_length=100, blank=True, help_text='Cantidad o criterio a alcanzar.'
    )
    horas_previstas = models.DecimalField(
        'horas previstas', max_digits=6, decimal_places=1, validators=[MinValueValidator(0)]
    )
    fecha_limite = models.DateField('fecha límite')

    class Meta:
        verbose_name = 'actividad del plan'
        verbose_name_plural = 'actividades del plan'
        ordering = ['dimension__nombre', 'fecha_limite', 'pk']

    def __str__(self):
        return self.descripcion

    @property
    def nombre_indicador(self):
        return str(self.indicador) if self.indicador_id else self.indicador_texto

    def clean(self):
        errores = {}
        if self.tipo_id and self.dimension_id and self.tipo.dimension_id != self.dimension_id:
            errores['tipo'] = 'Ese tipo pertenece a otra dimensión.'
        if self.indicador_id and self.indicador_texto:
            errores['indicador_texto'] = 'Elija un indicador del catálogo o escriba otro, no ambos.'
        if self.plan_id and self.fecha_limite:
            curso = self.plan.curso
            if not curso.inicio <= self.fecha_limite <= curso.fin:
                errores['fecha_limite'] = (
                    f'Debe estar entre el {curso.inicio:%d/%m/%Y} y el {curso.fin:%d/%m/%Y}.'
                )
        if errores:
            raise ValidationError(errores)
