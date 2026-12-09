from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView

from core.mixins import SoloAdministradorMixin

from .forms import AccesoForm, CrearCuentaForm


class EntrarView(auth_views.LoginView):
    template_name = 'cuentas/entrar.html'
    authentication_form = AccesoForm
    redirect_authenticated_user = True


class CambiarClaveView(auth_views.PasswordChangeView):
    template_name = 'cuentas/cambiar_clave.html'
    success_url = reverse_lazy('core:inicio')

    def form_valid(self, form):
        form.user.debe_cambiar_clave = False
        respuesta = super().form_valid(form)  # Guarda el usuario y conserva la sesión.
        messages.success(self.request, 'Contraseña actualizada.')
        return respuesta


class CrearCuentaView(SoloAdministradorMixin, SuccessMessageMixin, CreateView):
    form_class = CrearCuentaForm
    template_name = 'cuentas/crear_cuenta.html'
    success_url = reverse_lazy('cuentas:crear')
    success_message = 'Cuenta «%(username)s» creada.'
