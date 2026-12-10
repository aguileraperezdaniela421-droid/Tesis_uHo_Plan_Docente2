from io import BytesIO

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import DetailView, FormView, ListView
from openpyxl import Workbook

from catalogos.models import Dimension
from core.mixins import SoloAdministradorMixin

from . import servicios
from .forms import ImportacionForm
from .lector import ErrorDeArchivo
from .models import ArchivoImportado
from .validacion import validar_filas

ENCABEZADOS = ['Código', 'Dimensión', 'Actividad', 'Indicador', 'Meta', 'Responsable', 'Semestre']
TIPO_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


class ListaView(SoloAdministradorMixin, ListView):
    template_name = 'importaciones/lista.html'
    paginate_by = 20
    queryset = ArchivoImportado.objects.select_related(
        'plan__curso', 'plan__sede', 'plan__facultad', 'plan__departamento', 'subido_por'
    )


class SubirView(SoloAdministradorMixin, FormView):
    form_class = ImportacionForm
    template_name = 'importaciones/subir.html'

    def form_valid(self, form):
        datos = form.cleaned_data
        try:
            self.archivo = servicios.subir(
                self.request.user, datos['curso'], datos['ambito'], datos['unidad'], datos['archivo']
            )
        except (ErrorDeArchivo, servicios.ImportacionError) as error:
            form.add_error('archivo', str(error))
            return self.form_invalid(form)
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('importaciones:previsualizar', args=[self.archivo.pk])


class PrevisualizarView(SoloAdministradorMixin, DetailView):
    model = ArchivoImportado
    template_name = 'importaciones/previsualizar.html'
    context_object_name = 'archivo'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        archivo = self.object
        pendiente = archivo.estado == ArchivoImportado.Estado.PENDIENTE
        filas = archivo.filas
        if pendiente:
            # Otra versión pudo confirmarse después de subir esta: se muestra lo que haría hoy.
            filas = servicios.clasificar(archivo.plan, validar_filas(filas))
        contexto.update(
            filas=filas,
            pendiente=pendiente,
            tiene_errores=any(f['accion'] == 'error' for f in filas),
            ausentes=servicios.ausentes(archivo.plan, filas),
        )
        return contexto


class PasoView(SoloAdministradorMixin, View):
    """Acción sobre una versión pendiente. Solo POST."""

    http_method_names = ['post']

    def post(self, request, pk):
        archivo = get_object_or_404(ArchivoImportado, pk=pk)
        try:
            messages.success(request, self.ejecutar(archivo, request.user))
        except servicios.ImportacionError as error:
            messages.error(request, str(error))
        return redirect('importaciones:previsualizar', pk=archivo.pk)


class ConfirmarView(PasoView):
    def ejecutar(self, archivo, usuario):
        resultado = servicios.confirmar(archivo, usuario)
        return (
            f'Importación confirmada: {resultado["creadas"]} actividades nuevas y '
            f'{resultado["actualizadas"]} actualizadas.'
        )


class DescartarView(PasoView):
    def ejecutar(self, archivo, usuario):
        servicios.descartar(archivo, usuario)
        return 'Versión descartada.'


class PlantillaView(SoloAdministradorMixin, View):
    def get(self, request):
        libro = Workbook()
        libro.active.title = 'Actividades'
        libro.active.append(ENCABEZADOS)
        dimensiones = libro.create_sheet('Dimensiones')
        for dimension in Dimension.objects.filter(activo=True):
            dimensiones.append([dimension.nombre])
        salida = BytesIO()
        libro.save(salida)
        respuesta = HttpResponse(salida.getvalue(), content_type=TIPO_XLSX)
        respuesta['Content-Disposition'] = 'attachment; filename="plantilla_plan_superior.xlsx"'
        return respuesta
