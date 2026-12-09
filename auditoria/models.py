from django.conf import settings
from django.db import models

INALTERABLE = 'Los registros de auditoría no se modifican ni se borran.'


class RegistroQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError(INALTERABLE)

    def delete(self):
        raise PermissionError(INALTERABLE)


class RegistroAuditoria(models.Model):
    class Accion(models.TextChoices):
        CREAR = 'crear', 'Creación'
        MODIFICAR = 'modificar', 'Modificación'
        BORRAR = 'borrar', 'Borrado'
        ENTRADA = 'entrada', 'Entrada'
        ENTRADA_FALLIDA = 'fallida', 'Entrada fallida'
        SALIDA = 'salida', 'Salida'

    fecha = models.DateTimeField('fecha', auto_now_add=True, db_index=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, null=True, blank=True, related_name='+'
    )
    # Copia del nombre: sirve también para intentos con usuarios que no existen.
    nombre_usuario = models.CharField('usuario', max_length=150, blank=True)
    ip = models.GenericIPAddressField('dirección IP', null=True, blank=True)
    accion = models.CharField('acción', max_length=10, choices=Accion)
    modelo = models.CharField('tipo de registro', max_length=60, blank=True)
    objeto_id = models.CharField(max_length=40, blank=True)
    objeto = models.CharField('registro', max_length=200, blank=True)
    cambios = models.JSONField('cambios', default=dict, blank=True)

    objects = RegistroQuerySet.as_manager()

    class Meta:
        ordering = ['-fecha', '-pk']

    def __str__(self):
        return f'{self.get_accion_display()} {self.objeto}'.strip()

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError(INALTERABLE)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(INALTERABLE)
