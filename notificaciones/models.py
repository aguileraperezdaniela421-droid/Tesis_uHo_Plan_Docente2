"""Avisos internos para cada persona."""
from django.conf import settings
from django.db import models
from django.db.models import Q


class Notificacion(models.Model):
    destinatario = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name='notificaciones'
    )
    texto = models.CharField('aviso', max_length=250)
    url = models.CharField('enlace', max_length=200, blank=True)
    leida = models.BooleanField('leída', default=False)
    creada = models.DateTimeField('fecha', auto_now_add=True)
    # Identifica un aviso que no debe repetirse (por ejemplo, el de un plazo que vence).
    clave = models.CharField(max_length=100, blank=True)

    class Meta:
        verbose_name = 'notificación'
        verbose_name_plural = 'notificaciones'
        ordering = ['-creada', '-pk']
        constraints = [
            models.UniqueConstraint(
                fields=['destinatario', 'clave'], condition=~Q(clave=''),
                name='notificacion_clave_unica',
            )
        ]

    def __str__(self):
        return self.texto
