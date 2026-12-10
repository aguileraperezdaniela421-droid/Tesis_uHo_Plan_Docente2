from datetime import date

from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from catalogos.models import Configuracion
from planes.models import Plan

from . import permisos
from .forms import TareaForm
from .models import TareaDiaria


def _plan_consultable(usuario, pk):
    plan = get_object_or_404(Plan.objects.select_related('curso', 'profesor'), pk=pk)
    if not permisos.puede_consultar(usuario, plan):
        raise Http404
    return plan


def _exigir_escritura(usuario, plan):
    if not permisos.puede_escribir(usuario, plan):
        raise PermissionDenied


class AgendaMiaView(View):
    """Lleva a la agenda del plan abierto del curso activo (o del último abierto)."""

    def get(self, request):
        abiertos = Plan.objects.filter(profesor=request.user, versiones__isnull=False).distinct()
        activo = Configuracion.actual().curso_activo_id
        plan = abiertos.filter(curso=activo).first() or abiertos.order_by('-curso__inicio').first()
        if plan:
            return redirect('agenda:plan', pk=plan.pk)
        return render(request, 'agenda/lista.html', {'plan': None})


def _mes(texto):
    try:
        anio, mes = (int(parte) for parte in texto.split('-'))
        return date(anio, mes, 1)
    except (ValueError, AttributeError):
        hoy = timezone.localdate()
        return hoy.replace(day=1)


class AgendaPlanView(ListView):
    template_name = 'agenda/lista.html'
    context_object_name = 'tareas'

    def get_queryset(self):
        self.plan = _plan_consultable(self.request.user, self.kwargs['pk'])
        self.mes = _mes(self.request.GET.get('mes'))
        return self.plan.tareas.filter(
            fecha__year=self.mes.year, fecha__month=self.mes.month
        ).select_related('actividad').prefetch_related('evidencias')

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(
            plan=self.plan,
            mes=self.mes,
            total_horas=self.object_list.aggregate(total=Sum('horas'))['total'] or 0,
            puede_escribir=permisos.puede_escribir(self.request.user, self.plan),
        )
        return contexto


class TareaDetalleView(DetailView):
    template_name = 'agenda/tarea.html'
    context_object_name = 'tarea'

    def get_object(self, queryset=None):
        tarea = get_object_or_404(TareaDiaria.objects.select_related('plan', 'actividad'), pk=self.kwargs['pk'])
        _plan_consultable(self.request.user, tarea.plan_id)
        return tarea

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['puede_escribir'] = permisos.puede_escribir(self.request.user, self.object.plan)
        return contexto


class TareaEscrituraMixin(SuccessMessageMixin):
    """Pantallas que modifican la agenda: solo el autor y con la agenda abierta."""

    template_name = 'crud/formulario.html'

    def get_success_url(self):
        return reverse('agenda:plan', args=[self.plan.pk]) + f'?mes={self.object.fecha:%Y-%m}'

    def get_context_data(self, **kwargs):
        url_lista = reverse('agenda:plan', args=[self.plan.pk])
        return super().get_context_data(titulo='Tarea', url_lista=url_lista, **kwargs)


class TareaCrearView(TareaEscrituraMixin, CreateView):
    form_class = TareaForm
    success_message = 'Tarea registrada.'
    extra_context = {'encabezado': 'Nueva tarea'}

    def dispatch(self, request, *args, **kwargs):
        self.plan = _plan_consultable(request.user, kwargs['pk'])
        _exigir_escritura(request.user, self.plan)
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'instance': TareaDiaria(plan=self.plan)}


class MiTareaMixin(TareaEscrituraMixin):
    model = TareaDiaria

    def dispatch(self, request, *args, **kwargs):
        tarea = get_object_or_404(TareaDiaria, pk=kwargs['pk'])
        self.plan = _plan_consultable(request.user, tarea.plan_id)
        _exigir_escritura(request.user, self.plan)
        return super().dispatch(request, *args, **kwargs)


class TareaEditarView(MiTareaMixin, UpdateView):
    form_class = TareaForm
    success_message = 'Cambios guardados.'
    extra_context = {'encabezado': 'Editar tarea'}


class TareaBorrarView(MiTareaMixin, DeleteView):
    template_name = 'crud/confirmar_borrado.html'

    def form_valid(self, form):
        messages.success(self.request, 'Tarea borrada.')
        return super().form_valid(form)
