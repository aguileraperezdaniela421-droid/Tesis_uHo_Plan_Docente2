from django.contrib.auth.mixins import UserPassesTestMixin
from django.views.generic import ListView

from .forms import FiltroAuditoriaForm
from .models import RegistroAuditoria


class AuditoriaListaView(UserPassesTestMixin, ListView):
    """Solo lectura y solo para el Superadmin."""

    template_name = 'auditoria/lista.html'
    paginate_by = 50

    def test_func(self):
        return self.request.user.is_superuser

    def get_queryset(self):
        self.filtro = FiltroAuditoriaForm(self.request.GET or None)
        registros = RegistroAuditoria.objects.all()
        if not self.filtro.is_bound:
            return registros
        self.filtro.is_valid()  # Los filtros no válidos se señalan y no se aplican.
        datos = self.filtro.cleaned_data
        if datos.get('usuario'):
            registros = registros.filter(nombre_usuario__icontains=datos['usuario'])
        if datos.get('accion'):
            registros = registros.filter(accion=datos['accion'])
        if datos.get('desde'):
            registros = registros.filter(fecha__date__gte=datos['desde'])
        if datos.get('hasta'):
            registros = registros.filter(fecha__date__lte=datos['hasta'])
        return registros

    def get_context_data(self, **kwargs):
        return super().get_context_data(filtro=self.filtro, **kwargs)
