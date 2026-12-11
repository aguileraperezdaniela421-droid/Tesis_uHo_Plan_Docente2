from datetime import date

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import ProtectedError, Sum
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from catalogos.models import Configuracion
from evaluaciones.flujo import MENSAJE_EVALUADO, semestre_evaluado
from evaluaciones.models import EvaluacionParcial
from planes.models import ActividadPlan, Plan

from . import permisos, servicios
from .forms import EvidenciaForm, TareaForm
from .models import Evidencia, TareaDiaria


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
        contexto.update(
            puede_escribir=permisos.puede_escribir(self.request.user, self.object.plan),
            evidencias=self.object.evidencias.all(),
            form=kwargs.get('form') or EvidenciaForm(),
        )
        return contexto

    def post(self, request, pk):
        self.object = self.get_object()
        _exigir_escritura(request.user, self.object.plan)
        if semestre_evaluado(self.object.plan, self.object.fecha):
            messages.error(request, MENSAJE_EVALUADO)
            return redirect('agenda:tarea', pk=self.object.pk)
        form = EvidenciaForm(request.POST, request.FILES)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))
        servicios.guardar_evidencia(request.user, form.cleaned_data['archivo'], tarea=self.object)
        messages.success(request, 'Evidencia adjuntada.')
        return redirect('agenda:tarea', pk=self.object.pk)


class EvidenciasActividadView(View):
    """Evidencias que prueban una actividad completa del plan."""

    template_name = 'agenda/evidencias_actividad.html'

    def dispatch(self, request, *args, **kwargs):
        self.actividad = get_object_or_404(ActividadPlan.objects.select_related('plan'), pk=kwargs['pk'])
        self.plan = _plan_consultable(request.user, self.actividad.plan_id)
        return super().dispatch(request, *args, **kwargs)

    def mostrar(self, form):
        return render(self.request, self.template_name, {
            'actividad': self.actividad,
            'plan': self.plan,
            'evidencias': self.actividad.evidencias.all(),
            'form': form,
            'puede_escribir': permisos.puede_escribir(self.request.user, self.plan),
        })

    def get(self, request, pk):
        return self.mostrar(EvidenciaForm())

    def post(self, request, pk):
        _exigir_escritura(request.user, self.plan)
        form = EvidenciaForm(request.POST, request.FILES)
        if not form.is_valid():
            return self.mostrar(form)
        servicios.guardar_evidencia(request.user, form.cleaned_data['archivo'], actividad=self.actividad)
        messages.success(request, 'Evidencia adjuntada.')
        return redirect('agenda:evidencias_actividad', pk=self.actividad.pk)


def _evidencia_consultable(usuario, pk):
    evidencia = get_object_or_404(
        Evidencia.objects.select_related('tarea__plan', 'actividad__plan'), pk=pk
    )
    _plan_consultable(usuario, evidencia.plan.pk)
    return evidencia


class DescargarView(View):
    def get(self, request, pk):
        evidencia = _evidencia_consultable(request.user, pk)
        return FileResponse(
            evidencia.archivo.open('rb'), as_attachment=True, filename=evidencia.nombre_original
        )


class EvidenciaBorrarView(View):
    http_method_names = ['post']

    def post(self, request, pk):
        evidencia = _evidencia_consultable(request.user, pk)
        _exigir_escritura(request.user, evidencia.plan)
        if evidencia.tarea_id:
            destino = reverse('agenda:tarea', args=[evidencia.tarea_id])
            bloqueo = MENSAJE_EVALUADO if semestre_evaluado(
                evidencia.plan, evidencia.tarea.fecha
            ) else ''
        else:
            destino = reverse('agenda:evidencias_actividad', args=[evidencia.actividad_id])
            # El evaluador ya la tuvo a la vista: se conserva.
            vista = EvaluacionParcial.objects.filter(
                plan=evidencia.plan, fecha__gte=evidencia.subida
            ).exists()
            bloqueo = 'Esta evidencia ya se tuvo en cuenta en una evaluación: no se puede borrar.' if vista else ''
        if bloqueo:
            messages.error(request, bloqueo)
            return redirect(destino)
        servicios.borrar_evidencia(evidencia)
        messages.success(request, 'Evidencia borrada.')
        return redirect(destino)


class TareaEscrituraMixin(SuccessMessageMixin):
    """Pantallas que modifican la agenda: solo el autor y con la agenda abierta."""

    template_name = 'crud/formulario.html'

    def get_success_url(self):
        return reverse('agenda:plan', args=[self.plan.pk]) + f'?mes={self.object.fecha:%Y-%m}'

    def get_context_data(self, **kwargs):
        url_lista = reverse('agenda:plan', args=[self.plan.pk])
        return super().get_context_data(titulo='Tarea', url_lista=url_lista, **kwargs)


class RevalidarHorasMixin:
    """Crear o editar una tarea: se bloquea al profesor y se valida de nuevo al guardar, para que
    dos envíos simultáneos no superen juntos las 24 h del día (en PostgreSQL; SQLite ya serializa
    las escrituras)."""

    def form_valid(self, form):
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=self.plan.profesor_id)
            try:
                form.instance.full_clean()
            except ValidationError as error:
                form.add_error(None, error)
                return self.form_invalid(form)
            return super().form_valid(form)


class TareaCrearView(RevalidarHorasMixin, TareaEscrituraMixin, CreateView):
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
        if semestre_evaluado(self.plan, tarea.fecha):
            messages.error(request, MENSAJE_EVALUADO)
            return redirect('agenda:tarea', pk=tarea.pk)
        return super().dispatch(request, *args, **kwargs)


class TareaEditarView(RevalidarHorasMixin, MiTareaMixin, UpdateView):
    form_class = TareaForm
    success_message = 'Cambios guardados.'
    extra_context = {'encabezado': 'Editar tarea'}


class TareaBorrarView(MiTareaMixin, DeleteView):
    template_name = 'crud/confirmar_borrado.html'

    def form_valid(self, form):
        try:
            respuesta = super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, 'Borre primero sus evidencias: no se pierden en silencio.')
            return redirect('agenda:tarea', pk=self.object.pk)
        messages.success(self.request, 'Tarea borrada.')
        return respuesta
