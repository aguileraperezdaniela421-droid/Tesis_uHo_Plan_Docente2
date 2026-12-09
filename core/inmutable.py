"""Registros que, una vez creados, no se modifican ni se borran desde la aplicación."""
from django.db import models

MENSAJE = 'Este registro es histórico: no se modifica ni se borra.'


class InmutableQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError(MENSAJE)

    def delete(self):
        raise PermissionError(MENSAJE)


class Inmutable(models.Model):
    objects = InmutableQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError(MENSAJE)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError(MENSAJE)
