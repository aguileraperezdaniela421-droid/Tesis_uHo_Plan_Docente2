from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from core.vigencia import VigenciaQuerySet


class Usuario(AbstractUser):
    """Usuario del sistema. `aga_id` se usará al integrar la autenticación institucional."""

    aga_id = models.CharField(
        'identificador AGA', max_length=150, unique=True, null=True, blank=True
    )
    debe_cambiar_clave = models.BooleanField('debe cambiar la contraseña', default=False)

    def save(self, *args, **kwargs):
        # Un texto vacío chocaría con la restricción de unicidad; se guarda como nulo.
        self.aga_id = self.aga_id or None
        super().save(*args, **kwargs)

    @property
    def nombre_visible(self):
        return self.get_full_name() or self.get_username()


class PerfilDocente(models.Model):
    class Categoria(models.TextChoices):
        INSTRUCTOR = 'instructor', 'Instructor'
        ASISTENTE = 'asistente', 'Asistente'
        AUXILIAR = 'auxiliar', 'Auxiliar'
        TITULAR = 'titular', 'Titular'

    usuario = models.OneToOneField(Usuario, models.PROTECT, related_name='perfil_docente')
    departamento = models.ForeignKey(
        'estructura.Departamento', models.PROTECT, related_name='docentes'
    )
    categoria = models.CharField('categoría docente', max_length=12, choices=Categoria)
    activo = models.BooleanField('activo como docente', default=True)

    def __str__(self):
        return f'{self.usuario.nombre_visible} ({self.departamento})'


class AsignacionRol(models.Model):
    """Rol concedido a un usuario durante un período, con su ámbito organizativo."""

    class Rol(models.TextChoices):
        DIRECTIVO = 'directivo', 'Directivo autorizado'
        ADMINISTRADOR = 'administrador', 'Administrador institucional'

    usuario = models.ForeignKey(Usuario, models.PROTECT, related_name='asignaciones')
    rol = models.CharField('rol', max_length=15, choices=Rol)
    sede = models.ForeignKey('estructura.Sede', models.PROTECT, null=True, blank=True)
    facultad = models.ForeignKey(
        'estructura.Facultad', models.PROTECT, null=True, blank=True,
        verbose_name='facultad o centro',
    )
    departamento = models.ForeignKey(
        'estructura.Departamento', models.PROTECT, null=True, blank=True
    )
    desde = models.DateField('vigente desde')
    hasta = models.DateField(
        'vigente hasta', null=True, blank=True, help_text='Dejar vacío si no tiene fecha de fin.'
    )

    objects = VigenciaQuerySet.as_manager()

    class Meta:
        ordering = ['-desde']
        constraints = [
            models.CheckConstraint(
                condition=Q(hasta__isnull=True) | Q(hasta__gte=F('desde')),
                name='asignacion_fechas_en_orden',
                violation_error_message='La fecha final no puede ser anterior a la inicial.',
            )
        ]

    def __str__(self):
        return f'{self.get_rol_display()}: {self.usuario.nombre_visible}'

    @property
    def ambito(self):
        return self.departamento or self.facultad or self.sede or 'Toda la institución'

    def clean(self):
        unidades = sum(
            1 for unidad in (self.sede_id, self.facultad_id, self.departamento_id) if unidad
        )
        if self.rol == self.Rol.DIRECTIVO and unidades != 1:
            raise ValidationError('Elija una sola unidad: sede, facultad o departamento.')
        if self.rol == self.Rol.ADMINISTRADOR and unidades:
            raise ValidationError('El administrador es institucional: no elija ninguna unidad.')
