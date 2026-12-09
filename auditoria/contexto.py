"""Petición en curso, para saber quién hizo cada cambio."""
from contextvars import ContextVar

_peticion = ContextVar('peticion', default=None)


def peticion_actual():
    return _peticion.get()


class AuditoriaMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        marca = _peticion.set(request)
        try:
            return self.get_response(request)
        finally:
            _peticion.reset(marca)
