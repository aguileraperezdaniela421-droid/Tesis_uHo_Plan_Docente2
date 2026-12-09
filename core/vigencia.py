"""Registros válidos durante un período (jefaturas y asignaciones de rol)."""
from django.db import models
from django.db.models import Q
from django.utils import timezone


class VigenciaQuerySet(models.QuerySet):
    """Requiere los campos `desde` y `hasta` (este puede ser nulo). Ambas fechas se incluyen."""

    def vigentes(self, fecha=None):
        fecha = fecha or timezone.localdate()
        return self.filter(Q(hasta__isnull=True) | Q(hasta__gte=fecha), desde__lte=fecha)


def estado_vigencia(registro):
    hoy = timezone.localdate()
    if registro.desde > hoy:
        return 'Futura'
    if registro.hasta and registro.hasta < hoy:
        return 'Finalizada'
    return 'Vigente'
