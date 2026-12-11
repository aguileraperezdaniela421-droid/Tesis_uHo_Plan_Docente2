"""Tokens personales para la API. Solo se guarda su huella SHA-256, nunca el token."""
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

MAX_ACTIVOS = 5
DIAS_VIGENCIA = 90


def _huella(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


class TokenAPI(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name='tokens_api')
    nombre = models.CharField('nombre', max_length=80, help_text='Para qué se usa, por ejemplo "Informe de la facultad".')
    prefijo = models.CharField('inicio del token', max_length=11)
    huella = models.CharField(max_length=64, unique=True)
    creado = models.DateTimeField('creado', auto_now_add=True)
    caduca = models.DateTimeField('caduca', null=True, blank=True)
    ultimo_uso = models.DateTimeField('último uso', null=True, blank=True)
    revocado = models.DateTimeField('revocado', null=True, blank=True)

    class Meta:
        verbose_name = 'token de API'
        verbose_name_plural = 'tokens de API'
        ordering = ['revocado', '-creado']

    def __str__(self):
        return f'{self.nombre} ({self.prefijo}…)'

    @property
    def activo(self):
        return self.revocado is None and (self.caduca is None or self.caduca > timezone.now())

    @classmethod
    def emitir(cls, usuario, nombre):
        """Crea un token y devuelve (registro, token en claro). El token no se vuelve a mostrar."""
        activos = cls.objects.filter(usuario=usuario, revocado__isnull=True, caduca__gt=timezone.now())
        if activos.count() >= MAX_ACTIVOS:
            raise ValidationError(f'Ya tiene {MAX_ACTIVOS} tokens activos: revoque alguno.')
        secreto = f'pd_{secrets.token_urlsafe(32)}'
        token = cls.objects.create(
            usuario=usuario, nombre=nombre.strip()[:80], prefijo=secreto[:11],
            huella=_huella(secreto), caduca=timezone.now() + timedelta(days=DIAS_VIGENCIA),
        )
        return token, secreto

    @classmethod
    def autenticar(cls, secreto):
        """La persona dueña de un token activo, o None."""
        if not secreto:
            return None
        # Ni revocado, ni caducado, ni de una cuenta inactiva o con cambio de clave pendiente.
        token = cls.objects.filter(
            huella=_huella(secreto), revocado__isnull=True, caduca__gt=timezone.now(),
            usuario__is_active=True, usuario__debe_cambiar_clave=False,
        ).select_related('usuario').first()
        if token is None:
            return None
        # Sin auditar: sería un registro por cada petición.
        cls.objects.filter(pk=token.pk).update(ultimo_uso=timezone.now())
        return token.usuario

    def revocar(self):
        if self.revocado is None:
            self.revocado = timezone.now()
            self.save(update_fields=['revocado'])
