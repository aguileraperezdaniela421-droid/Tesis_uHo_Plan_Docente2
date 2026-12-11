"""Cursos académicos, catálogos, plantillas y configuración general."""
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower

from core.nombres import NombreUnicoMixin

from cuentas.models import PerfilDocente


def _nombre_unico(nombre, mensaje, *extra):
    return models.UniqueConstraint(
        Lower('nombre'), *extra, name=nombre, violation_error_message=mensaje
    )


class CursoAcademico(NombreUnicoMixin, models.Model):
    """Año académico, por ejemplo 2026-2027. No es una asignatura."""

    ambito_nombre = ()
    mensaje_nombre = 'Ya existe un curso con ese nombre.'

    nombre = models.CharField('nombre', max_length=30)
    inicio = models.DateField('fecha de inicio')
    fin = models.DateField('fecha de fin')

    class Meta:
        verbose_name = 'curso académico'
        verbose_name_plural = 'cursos académicos'
        ordering = ['-inicio']
        constraints = [
            _nombre_unico('curso_nombre_unico', 'Ya existe un curso con ese nombre.'),
            models.CheckConstraint(
                condition=Q(fin__gt=F('inicio')),
                name='curso_fechas_en_orden',
                violation_error_message='La fecha de fin debe ser posterior a la de inicio.',
            ),
        ]

    def __str__(self):
        return self.nombre

    def clean(self):
        if not self.inicio or not self.fin:
            return
        choque = CursoAcademico.objects.exclude(pk=self.pk).filter(
            inicio__lte=self.fin, fin__gte=self.inicio
        ).first()
        if choque:
            raise ValidationError(f'Las fechas se solapan con el curso {choque}.')
        if self.pk:
            self._exigir_que_contenga_lo_registrado()

    def _exigir_que_contenga_lo_registrado(self):
        """Cambiar las fechas no puede dejar fuera semestres, fechas límite ni tareas."""
        from agenda.models import TareaDiaria
        from planes.models import ActividadPlan

        fuera = (~Q(inicio__gte=self.inicio) | ~Q(fin__lte=self.fin))
        problemas = []
        if self.semestres.filter(fuera).exists():
            problemas.append('semestres')
        fuera_fecha = Q(fecha_limite__lt=self.inicio) | Q(fecha_limite__gt=self.fin)
        if ActividadPlan.objects.filter(fuera_fecha, plan__curso=self).exists():
            problemas.append('fechas límite de actividades')
        fuera_tarea = Q(fecha__lt=self.inicio) | Q(fecha__gt=self.fin)
        if TareaDiaria.objects.filter(fuera_tarea, plan__curso=self).exists():
            problemas.append('tareas de la agenda')
        if problemas:
            raise ValidationError(
                'Con esas fechas quedarían fuera del curso: ' + ', '.join(problemas)
                + '. Ajústelos antes de cambiar el curso.'
            )


class Semestre(models.Model):
    class Numero(models.IntegerChoices):
        PRIMERO = 1, 'Primer semestre'
        SEGUNDO = 2, 'Segundo semestre'

    curso = models.ForeignKey(CursoAcademico, models.PROTECT, related_name='semestres')
    numero = models.PositiveSmallIntegerField('semestre', choices=Numero)
    inicio = models.DateField('fecha de inicio')
    fin = models.DateField('fecha de fin')
    evaluacion_apertura = models.DateField('apertura de la evaluación')
    evaluacion_cierre = models.DateField('cierre de la evaluación')

    class Meta:
        ordering = ['-curso__inicio', 'numero']
        constraints = [
            models.UniqueConstraint(
                fields=['curso', 'numero'],
                name='semestre_unico_por_curso',
                violation_error_message='El curso ya tiene ese semestre.',
            )
        ]

    def __str__(self):
        return f'{self.get_numero_display()} {self.curso}'

    def clean(self):
        fechas = (self.inicio, self.fin, self.evaluacion_apertura, self.evaluacion_cierre)
        if not self.curso_id or not all(fechas) or not self.numero:
            return
        if self.fin <= self.inicio:
            raise ValidationError('El semestre debe terminar después de empezar.')
        if self.inicio < self.curso.inicio or self.fin > self.curso.fin:
            raise ValidationError('El semestre debe quedar dentro de las fechas del curso.')
        if self.evaluacion_apertura < self.inicio:
            raise ValidationError('La evaluación no puede abrirse antes de empezar el semestre.')
        if self.evaluacion_cierre < self.evaluacion_apertura:
            raise ValidationError('La evaluación no puede cerrar antes de abrir.')
        for otro in Semestre.objects.filter(curso_id=self.curso_id).exclude(pk=self.pk):
            en_orden = (
                otro.fin < self.inicio if otro.numero < self.numero else self.fin < otro.inicio
            )
            if otro.numero != self.numero and not en_orden:
                raise ValidationError('El segundo semestre debe empezar al terminar el primero.')


class DimensionQuerySet(models.QuerySet):
    def delete(self):
        raise PermissionError('Las dimensiones no se borran: se desactivan.')


class Dimension(NombreUnicoMixin, models.Model):
    """No se borra, para no romper los planes que ya la usan."""

    ambito_nombre = ()
    mensaje_nombre = 'Ya existe una dimensión con ese nombre.'

    nombre = models.CharField('nombre', max_length=80)
    activo = models.BooleanField('activa', default=True)

    objects = DimensionQuerySet.as_manager()

    class Meta:
        verbose_name = 'dimensión'
        verbose_name_plural = 'dimensiones'
        ordering = ['nombre']
        constraints = [
            _nombre_unico('dimension_nombre_unico', 'Ya existe una dimensión con ese nombre.')
        ]

    def __str__(self):
        return self.nombre

    def delete(self, *args, **kwargs):
        raise PermissionError('Las dimensiones no se borran: se desactivan.')


class TipoActividad(NombreUnicoMixin, models.Model):
    ambito_nombre = ('dimension',)
    mensaje_nombre = 'Esa dimensión ya tiene un tipo con ese nombre.'

    dimension = models.ForeignKey(
        Dimension, models.PROTECT, related_name='tipos', verbose_name='dimensión'
    )
    nombre = models.CharField('nombre', max_length=120)
    activo = models.BooleanField('activo', default=True)

    class Meta:
        verbose_name = 'tipo de actividad'
        verbose_name_plural = 'tipos de actividad'
        ordering = ['dimension__nombre', 'nombre']
        constraints = [
            _nombre_unico(
                'tipo_nombre_unico_por_dimension',
                'Esa dimensión ya tiene un tipo con ese nombre.',
                'dimension',
            )
        ]

    def __str__(self):
        return self.nombre

    def clean(self):
        if not self.pk or not self.dimension_id:
            return
        anterior = TipoActividad.objects.filter(pk=self.pk).values_list('dimension', flat=True).first()
        if anterior == self.dimension_id:
            return
        from planes.models import ActividadPlan

        en_uso = (
            ActividadPlantilla.objects.filter(tipo=self).exists()
            or ActividadPlan.objects.filter(tipo=self).exists()
        )
        if en_uso:
            raise ValidationError({
                'dimension': 'Este tipo ya se usa en plantillas o planes: cree otro tipo en la '
                'otra dimensión y desactive este.'
            })


class Indicador(NombreUnicoMixin, models.Model):
    """Catálogo independiente: no depende de dimensiones ni de tipos."""

    ambito_nombre = ()
    mensaje_nombre = 'Ya existe un indicador con ese nombre.'

    class Metodo(models.TextChoices):
        CUANTITATIVO = 'cuantitativo', 'Cuantitativo'
        CUALITATIVO = 'cualitativo', 'Cualitativo'

    nombre = models.CharField('nombre', max_length=150)
    metodo = models.CharField('método de medición', max_length=12, choices=Metodo)
    unidad = models.CharField(
        'unidad', max_length=40, blank=True, help_text='Solo para indicadores cuantitativos.'
    )
    activo = models.BooleanField('activo', default=True)

    class Meta:
        verbose_name_plural = 'indicadores'
        ordering = ['nombre']
        constraints = [
            _nombre_unico('indicador_nombre_unico', 'Ya existe un indicador con ese nombre.')
        ]

    def __str__(self):
        return self.nombre

    def clean(self):
        if self.metodo == self.Metodo.CUANTITATIVO and not self.unidad:
            raise ValidationError({'unidad': 'Indique la unidad (artículos, horas, cursos…).'})
        if self.metodo == self.Metodo.CUALITATIVO and self.unidad:
            raise ValidationError({'unidad': 'Un indicador cualitativo no lleva unidad.'})


class Plantilla(models.Model):
    """Actividades sugeridas para una categoría docente."""

    nombre = models.CharField('nombre', max_length=120)
    categoria = models.CharField(
        'categoría docente',
        max_length=12,
        choices=PerfilDocente.Categoria,
        unique=True,
        error_messages={'unique': 'Ya existe una plantilla para esa categoría.'},
    )
    activo = models.BooleanField('activa', default=True)

    class Meta:
        ordering = ['categoria']

    def __str__(self):
        return self.nombre


class ActividadPlantilla(models.Model):
    plantilla = models.ForeignKey(Plantilla, models.PROTECT, related_name='actividades')
    dimension = models.ForeignKey(Dimension, models.PROTECT, verbose_name='dimensión')
    tipo = models.ForeignKey(
        TipoActividad, models.PROTECT, null=True, blank=True, verbose_name='tipo de actividad'
    )
    descripcion = models.CharField('descripción', max_length=250)
    horas_previstas = models.DecimalField(
        'horas previstas', max_digits=6, decimal_places=1, validators=[MinValueValidator(0)]
    )

    class Meta:
        verbose_name = 'actividad de plantilla'
        verbose_name_plural = 'actividades de plantilla'
        ordering = ['plantilla__categoria', 'dimension__nombre', 'descripcion']

    def __str__(self):
        return self.descripcion

    def clean(self):
        if self.tipo_id and self.dimension_id and self.tipo.dimension_id != self.dimension_id:
            raise ValidationError({'tipo': 'Ese tipo pertenece a otra dimensión.'})


class Configuracion(models.Model):
    """Configuración general: un único registro."""

    curso_activo = models.ForeignKey(
        CursoAcademico, models.PROTECT, null=True, blank=True, verbose_name='curso activo'
    )
    dias_aviso = models.PositiveSmallIntegerField(
        'días de aviso antes de un vencimiento',
        default=7,
        validators=[MaxValueValidator(90)],
    )

    class Meta:
        verbose_name = 'configuración general'

    def __str__(self):
        return 'Configuración general'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def actual(cls):
        return cls.objects.filter(pk=1).first() or cls(pk=1)


class ResultadoEvaluacion(NombreUnicoMixin, models.Model):
    """Escala de evaluación del plan. Se ajusta a la norma institucional vigente."""

    ambito_nombre = ()
    mensaje_nombre = 'Ya existe un resultado con ese nombre.'

    nombre = models.CharField('nombre', max_length=60)
    orden = models.PositiveSmallIntegerField('orden', help_text='Posición en la escala (1 = mejor).')
    activo = models.BooleanField('activo', default=True)

    class Meta:
        verbose_name = 'resultado de evaluación'
        verbose_name_plural = 'resultados de evaluación'
        ordering = ['orden', 'nombre']
        constraints = [
            _nombre_unico('resultado_nombre_unico', 'Ya existe un resultado con ese nombre.')
        ]

    def __str__(self):
        return self.nombre
