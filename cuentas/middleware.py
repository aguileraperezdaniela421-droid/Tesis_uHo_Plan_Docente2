from django.shortcuts import redirect
from django.urls import reverse


class CambioClaveObligatorioMiddleware:
    """Quien recibió una clave inicial debe cambiarla antes de usar el sistema."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = request.user
        if usuario.is_authenticated and usuario.debe_cambiar_clave and usuario.has_usable_password():
            permitidas = (reverse('cuentas:cambiar_clave'), reverse('cuentas:salir'))
            if request.path not in permitidas:
                return redirect('cuentas:cambiar_clave')
        return self.get_response(request)
