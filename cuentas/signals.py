from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver

from . import bloqueo


@receiver(user_login_failed)
def contar_fallo(sender, credentials, request=None, **kwargs):
    if credentials.get('username'):
        bloqueo.registrar_fallo(request, credentials['username'])


@receiver(user_logged_in)
def reiniciar_fallos(sender, request, user, **kwargs):
    bloqueo.limpiar(request, user.get_username())
