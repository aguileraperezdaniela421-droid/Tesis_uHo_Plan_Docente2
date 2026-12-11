"""Tokens personales para la API. Solo se guarda su huella SHA-256, nunca el token."""
import hashlib
import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

MAX_ACTIVOS = 5


def _huella(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


class TokenAPI(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name='tokens_api')
    nombre = models.CharField('nombre', max_length=80, help_text='Para qué se usa, por ejemplo "Informe de la facultad".')
    prefijo = models.CharField('inicio del token', max_length=11)
    huella = models.CharField(max_length=64, unique=True)
    creado = models.DateTimeField('creado', auto_now_add=True)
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
        return self.revocado is None

    @classmethod
    def emitir(cls, usuario, nombre):
        """Crea un token y devuelve (registro, token en claro). El token no se vuelve a mostrar."""
        if cls.objects.filter(usuario=usuario, revocado__isnull=True).count() >= MAX_ACTIVOS:
            raise ValidationError(f'Ya tiene {MAX_ACTIVOS} tokens activos: revoque alguno.')
        secreto = f'pd_{secrets.token_urlsafe(32)}'
        token = cls.objects.create(
            usuario=usuario, nombre=nombre.strip()[:80], prefijo=secreto[:11], huella=_huella(secreto)
        )
        return token, secreto

    @classmethod
    def autenticar(cls, secreto):
        """La persona dueña de un token activo, o None."""
        if not secreto:
            return None
        token = cls.objects.filter(
            huella=_huella(secreto), revocado__isnull=True, usuario__is_active=True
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
