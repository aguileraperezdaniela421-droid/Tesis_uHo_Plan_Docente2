import time

from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import urlencode


class ConfirmarClaveMixin:
    """El Superadmin debe haber escrito su contraseña hace poco para cambiar roles."""

    def url_retorno(self):
        return self.request.get_full_path()

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_superuser:
            confirmada = request.session.get('clave_confirmada_en', 0)
            if time.time() - confirmada > settings.CONFIRMACION_MINUTOS * 60:
                parametros = urlencode({'next': self.url_retorno()})
                parametros = parametros.replace('%2F', '/')
                return redirect(f"{reverse('cuentas:confirmar')}?{parametros}")
        return super().dispatch(request, *args, **kwargs)
