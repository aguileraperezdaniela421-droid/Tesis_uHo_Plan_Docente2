"""Bloqueo temporal tras varios intentos fallidos, por usuario y equipo."""
import hashlib

from django.conf import settings
from django.core.cache import cache


def _clave(request, username):
    equipo = request.META.get('REMOTE_ADDR', '') if request else ''
    huella = hashlib.sha256(f'{username.lower()}|{equipo}'.encode()).hexdigest()
    return f'acceso-fallido:{huella}'


def esta_bloqueado(request, username):
    return cache.get(_clave(request, username), 0) >= settings.LOGIN_MAX_INTENTOS


def registrar_fallo(request, username):
    # Mientras dura el bloqueo no se cuenta más, para que termine a su hora.
    if esta_bloqueado(request, username):
        return
    clave = _clave(request, username)
    cache.set(clave, cache.get(clave, 0) + 1, settings.LOGIN_BLOQUEO_MINUTOS * 60)


def limpiar(request, username):
    cache.delete(_clave(request, username))
