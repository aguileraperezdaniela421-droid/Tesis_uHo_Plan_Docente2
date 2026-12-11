"""Bloqueo temporal tras varios intentos fallidos.

Dos contadores:
- por usuario y equipo: 5 intentos (LOGIN_MAX_INTENTOS) bloquean a ese usuario en ese equipo;
- por usuario, desde cualquier equipo: el triple, para que cambiar de dirección IP no permita
  probar contraseñas sin límite.

El contador se incrementa de forma atómica (`incr`), así que las peticiones simultáneas no se
pierden intentos.
"""
import hashlib

from django.conf import settings
from django.core.cache import cache

MAX_INTENTOS_USUARIO = settings.LOGIN_MAX_INTENTOS * 3


def _huella(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


def _claves(request, username):
    equipo = request.META.get('REMOTE_ADDR', '') if request else ''
    usuario = username.lower()
    return (
        f'acceso-fallido:{_huella(f"{usuario}|{equipo}")}',
        f'acceso-fallido-usuario:{_huella(usuario)}',
    )


def esta_bloqueado(request, username):
    por_equipo, por_usuario = _claves(request, username)
    return (
        cache.get(por_equipo, 0) >= settings.LOGIN_MAX_INTENTOS
        or cache.get(por_usuario, 0) >= MAX_INTENTOS_USUARIO
    )


def registrar_fallo(request, username):
    # Mientras dura el bloqueo no se cuenta más, para que termine a su hora.
    if esta_bloqueado(request, username):
        return
    duracion = settings.LOGIN_BLOQUEO_MINUTOS * 60
    for clave in _claves(request, username):
        cache.add(clave, 0, duracion)  # Solo crea el contador si no existe.
        try:
            cache.incr(clave)
        except ValueError:  # Caducó justo entre add e incr.
            cache.set(clave, 1, duracion)


def limpiar(request, username):
    cache.delete_many(_claves(request, username))
