from django.contrib import messages
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    FormView,
    ListView,
    UpdateView,
)

from . import servicios
from .forms import ActividadForm, CopiarForm, CrearPlanForm
from .models import ActividadPlan, Plan
from .permisos import planes_visibles


class MisPlanesView(ListView):
    template_name = 'planes/lista.html'

    def get_queryset(self):
        return (
            Plan.objects.filter(profesor=self.request.user)
            .select_related('curso', 'departamento')
            .annotate(horas=Sum('actividades__horas_previstas'))
        )


class CrearPlanView(UserPassesTestMixin, FormView):
    form_class = CrearPlanForm
    template_name = 'crud/formulario.html'
    extra_context = {'titulo': 'Nuevo plan', 'encabezado': 'Crear mi plan anual'}

    def test_func(self):
        perfil = getattr(self.request.user, 'perfil_docente', None)
        return perfil is not None and perfil.activo

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'profesor': self.request.user}

    def get_context_data(self, **kwargs):
        return super().get_context_data(url_lista=reverse('planes:lista'), **kwargs)

    def form_valid(self, form):
        plan = servicios.crear_plan(self.request.user, form.cleaned_data['curso'])
        messages.success(self.request, 'Plan creado como borrador.')
        return redirect('planes:detalle', plan.pk)


class PlanDetalleView(DetailView):
    template_name = 'planes/detalle.html'
    context_object_name = 'plan'

    def get_queryset(self):
        return planes_visibles(self.request.user).select_related(
            'curso', 'departamento', 'profesor'
        )

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        actividades = list(
            self.object.actividades.select_related('dimension', 'tipo', 'indicador')
        )
        horas = {}
        for actividad in actividades:
            nombre = actividad.dimension.nombre
            horas[nombre] = horas.get(nombre, 0) + actividad.horas_previstas
        contexto.update(
            actividades=actividades,
            horas_por_dimension=sorted(horas.items()),
            horas_total=sum(horas.values()),
            puede_editar=self.object.profesor_id == self.request.user.pk and self.object.editable,
        )
        return contexto


class MiPlanEditableMixin:
    """Pantallas que modifican un plan: solo su autor y solo si está en borrador o devuelto."""

    def buscar_plan(self):
        return get_object_or_404(Plan, pk=self.kwargs['pk'], profesor=self.request.user)

    def dispatch(self, request, *args, **kwargs):
        self.plan = self.buscar_plan()
        if not self.plan.editable:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse('planes:detalle', args=[self.plan.pk])

    def get_context_data(self, **kwargs):
        return super().get_context_data(url_lista=self.get_success_url(), **kwargs)


class ActividadCrearView(MiPlanEditableMixin, SuccessMessageMixin, CreateView):
    form_class = ActividadForm
    template_name = 'crud/formulario.html'
    extra_context = {'titulo': 'Actividad', 'encabezado': 'Añadir actividad'}
    success_message = 'Actividad añadida.'

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'instance': ActividadPlan(plan=self.plan)}


class MiActividadMixin(MiPlanEditableMixin):
    model = ActividadPlan

    def buscar_plan(self):
        actividad = get_object_or_404(
            ActividadPlan, pk=self.kwargs['pk'], plan__profesor=self.request.user
        )
        return actividad.plan


class ActividadEditarView(MiActividadMixin, SuccessMessageMixin, UpdateView):
    form_class = ActividadForm
    template_name = 'crud/formulario.html'
    extra_context = {'titulo': 'Actividad', 'encabezado': 'Editar actividad'}
    success_message = 'Cambios guardados.'


class ActividadBorrarView(MiActividadMixin, SuccessMessageMixin, DeleteView):
    template_name = 'crud/confirmar_borrado.html'
    success_message = 'Actividad borrada.'


class CopiarView(MiPlanEditableMixin, FormView):
    form_class = CopiarForm
    template_name = 'planes/copiar.html'

    def get_form_kwargs(self):
        self.disponibles = servicios.actividades_copiables(self.plan)
        return {**super().get_form_kwargs(), 'disponibles': self.disponibles}

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['anterior'] = servicios.plan_anterior(self.plan)
        return contexto

    def form_valid(self, form):
        copiadas = servicios.copiar_actividades(self.plan, form.cleaned_data['actividades'])
        messages.success(self.request, f'Actividades copiadas: {copiadas}.')
        return redirect(self.get_success_url())
