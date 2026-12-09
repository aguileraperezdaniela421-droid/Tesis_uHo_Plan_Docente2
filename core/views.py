from django.views.generic import TemplateView

from cuentas import permisos


class InicioView(TemplateView):
    template_name = 'core/inicio.html'

    def get_context_data(self, **kwargs):
        return super().get_context_data(roles=permisos.roles_de(self.request.user), **kwargs)
