"""Al cambiar la contraseña de una cuenta se revocan sus tokens de API.

Si alguien conocía la contraseña anterior y creó un token, el token deja de servir.
"""
from django.contrib.auth import get_user_model
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import TokenAPI

Usuario = get_user_model()


@receiver(pre_save, sender=Usuario)
def anotar_cambio_de_clave(sender, instance, raw=False, **kwargs):
    anterior = None
    if instance.pk and not raw:
        anterior = Usuario.objects.filter(pk=instance.pk).values_list('password', flat=True).first()
    instance._clave_cambiada = anterior is not None and anterior != instance.password


@receiver(post_save, sender=Usuario)
def revocar_tokens(sender, instance, created, raw=False, **kwargs):
    if raw or created or not getattr(instance, '_clave_cambiada', False):
        return
    for token in TokenAPI.objects.filter(usuario=instance, revocado__isnull=True):
        token.revocar()
