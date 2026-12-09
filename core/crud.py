"""Vistas base para los mantenimientos (listar, crear, editar y borrar).

Cada módulo declara sus columnas y rutas; las plantillas de `templates/crud/` son comunes.
"""
from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .mixins import SoloAdministradorMixin


class CrudMixin(SoloAdministradorMixin):
    titulo = ''
    ruta = ''  # Nombre de la ruta de la lista, por ejemplo "estructura:sedes".

    def get_success_url(self):
        return reverse(self.ruta)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(titulo=self.titulo, url_lista=reverse(self.ruta))
        return contexto


class ListaView(CrudMixin, ListView):
    template_name = 'crud/lista.html'
    paginate_by = 25
    columnas = ()  # Pares (encabezado, función que recibe el objeto).

    def puede_editar(self, objeto):
        return True

    def puede_borrar(self, objeto):
        return True

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['encabezados'] = [encabezado for encabezado, _ in self.columnas]
        contexto['filas'] = [
            {
                'celdas': [valor(objeto) for _, valor in self.columnas],
                'editar': (
                    reverse(f'{self.ruta}_editar', args=[objeto.pk])
                    if self.puede_editar(objeto)
                    else None
                ),
                'borrar': (
                    reverse(f'{self.ruta}_borrar', args=[objeto.pk])
                    if self.puede_borrar(objeto)
                    else None
                ),
            }
            for objeto in contexto['object_list']
        ]
        contexto['url_crear'] = reverse(f'{self.ruta}_crear')
        return contexto


class CrearView(CrudMixin, SuccessMessageMixin, CreateView):
    template_name = 'crud/formulario.html'
    success_message = 'Registro creado.'


class EditarView(CrudMixin, SuccessMessageMixin, UpdateView):
    template_name = 'crud/formulario.html'
    success_message = 'Cambios guardados.'


class BorrarView(CrudMixin, DeleteView):
    template_name = 'crud/confirmar_borrado.html'

    def form_valid(self, form):
        try:
            self.object.delete()
        except ProtectedError:
            messages.error(
                self.request,
                'No se puede borrar porque otros registros dependen de este. '
                'Puede marcarlo como inactivo.',
            )
        else:
            messages.success(self.request, 'Registro borrado.')
        return HttpResponseRedirect(self.get_success_url())
