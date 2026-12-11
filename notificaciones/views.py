from django.shortcuts import get_object_or_404, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import ListView

from .models import Notificacion


class ListaView(ListView):
    template_name = 'notificaciones/lista.html'
    context_object_name = 'avisos'
    paginate_by = 25

    def get_queryset(self):
        return self.request.user.notificaciones.all()


class AbrirView(View):
    """Marca el aviso como leído y lleva a su enlace, solo si es interno."""

    def get(self, request, pk):
        aviso = get_object_or_404(Notificacion, pk=pk, destinatario=request.user)
        if not aviso.leida:
            aviso.leida = True
            aviso.save(update_fields=['leida'])
        interno = aviso.url.startswith('/') and url_has_allowed_host_and_scheme(
            aviso.url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        )
        return redirect(aviso.url if interno else 'notificaciones:lista')


class LeerTodasView(View):
    def post(self, request):
        for aviso in request.user.notificaciones.filter(leida=False):
            aviso.leida = True
            aviso.save(update_fields=['leida'])
        return redirect('notificaciones:lista')
