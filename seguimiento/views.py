from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import TemplateView

from agenda import permisos
from planes.models import ActividadPlan, Plan
from planes.servicios import actividad_aprobada

from . import servicios
from .forms import AvanceForm
from .models import AvanceActividad


class AvanceActividadView(View):
    """Avance actual, historial y registro de avances de una actividad."""

    template_name = 'seguimiento/actividad.html'

    def dispatch(self, request, *args, **kwargs):
        self.actividad = get_object_or_404(
            ActividadPlan.objects.select_related(
                'plan__curso', 'plan__profesor', 'dimension', 'indicador'
            ),
            pk=kwargs['pk'],
        )
        self.plan = self.actividad.plan
        if not permisos.puede_consultar(request.user, self.plan):
            raise Http404
        # Una actividad añadida en una modificación aún sin aprobar no admite avances.
        self.pendiente = not actividad_aprobada(self.actividad)
        self.puede_escribir = (
            permisos.puede_escribir(request.user, self.plan) and not self.pendiente
        )
        return super().dispatch(request, *args, **kwargs)

    def nuevo_form(self, data=None):
        instancia = AvanceActividad(actividad=self.actividad, autor=self.request.user)
        return AvanceForm(data, instance=instancia)

    def mostrar(self, form):
        historial = list(self.actividad.avances.select_related('autor'))
        actual = historial[0] if historial else None
        return render(self.request, self.template_name, {
            'actividad': self.actividad,
            'plan': self.plan,
            'historial': historial,
            'actual': actual,
            'porcentaje': servicios.porcentaje(self.actividad, actual),
            'ejecutadas': self.actividad.tareas.aggregate(total=Sum('horas'))['total'] or 0,
            'puede_escribir': self.puede_escribir,
            'pendiente': self.pendiente,
            'form': form if self.puede_escribir else None,
        })

    def get(self, request, pk):
        return self.mostrar(self.nuevo_form())

    def post(self, request, pk):
        if not self.puede_escribir:
            raise PermissionDenied
        form = self.nuevo_form(request.POST)
        if not form.is_valid():
            return self.mostrar(form)
        form.save()
        messages.success(request, 'Avance registrado.')
        return redirect('seguimiento:actividad', pk=self.actividad.pk)


class SeguimientoPlanView(TemplateView):
    """Horas y avance por dimensión de un plan."""

    template_name = 'seguimiento/plan.html'

    def get_context_data(self, **kwargs):
        plan = get_object_or_404(
            Plan.objects.select_related('curso', 'profesor', 'departamento'), pk=kwargs['pk']
        )
        if not permisos.puede_consultar(self.request.user, plan):
            raise Http404
        filas, total, _ = servicios.resumen_plan(plan)
        return super().get_context_data(
            plan=plan, filas=filas, total=total,
            previstas=sum(f.previstas for f in filas),
            ejecutadas=sum(f.ejecutadas for f in filas),
            **kwargs,
        )
