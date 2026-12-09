from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView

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


class CrearCuentaView(UserPassesTestMixin, SuccessMessageMixin, CreateView):
    form_class = CrearCuentaForm
    template_name = 'cuentas/crear_cuenta.html'
    success_url = reverse_lazy('cuentas:crear')
    success_message = 'Cuenta «%(username)s» creada.'

    def test_func(self):
        # El rol de administrador institucional se incorpora en el módulo de usuarios y roles.
        return self.request.user.is_superuser
