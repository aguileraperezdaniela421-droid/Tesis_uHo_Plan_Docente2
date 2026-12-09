import time

from django.conf import settings
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse


class InactividadSuperadminMiddleware:
    """La sesión de un Superadmin caduca antes que la del resto."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and request.user.is_superuser:
            ahora = time.time()
            anterior = request.session.get('actividad_en')
            if anterior and ahora - anterior > settings.SUPERADMIN_SESION_MINUTOS * 60:
                logout(request)
            else:
                request.session['actividad_en'] = ahora
        return self.get_response(request)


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
