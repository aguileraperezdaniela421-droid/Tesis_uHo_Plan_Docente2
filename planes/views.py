from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError, Q, Sum
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    FormView,
    ListView,
    UpdateView,
)

from agenda.permisos import puede_escribir
from evaluaciones.servicios import pendientes
from seguimiento.servicios import actividades_aprobadas, atrasada, ponderado, porcentajes_de

from . import flujo, servicios
from .forms import ActividadForm, CopiarForm, CrearPlanForm, ObservacionesForm
from .models import ActividadPlan, Plan, VersionPlan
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
        try:
            plan = servicios.crear_plan(self.request.user, form.cleaned_data['curso'])
        except IntegrityError:  # Doble envío: el otro ya creó el plan de ese curso.
            messages.info(self.request, 'Ya tiene un plan para ese curso.')
            return redirect('planes:lista')
        messages.success(self.request, 'Plan creado como borrador.')
        return redirect('planes:detalle', plan.pk)


def _acciones(plan, usuario):
    """Qué puede hacer esta persona con el plan."""
    es_autor = plan.profesor_id == usuario.pk
    persona = flujo.aprobador(plan)
    decide = persona is not None and persona.pk == usuario.pk
    en_revision = plan.estado == Plan.Estado.REVISION
    return {
        'aprobador': persona,
        'puede_editar': es_autor and plan.editable,
        'puede_decidir': decide and en_revision,
        'puede_solicitar': es_autor
        and plan.estado == Plan.Estado.APROBADO
        and not plan.modificacion_solicitada
        and not flujo.cerrado(plan),
        'puede_autorizar': decide and plan.modificacion_solicitada and not flujo.cerrado(plan),
        'impedimento': flujo.impedimento_para_enviar(plan) if es_autor and plan.editable else '',
        'decisiones': plan.decisiones.select_related('autor', 'version'),
        'form_observaciones': ObservacionesForm(),
    }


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
            self.object.actividades.select_related(
                'dimension', 'tipo', 'indicador', 'actividad_superior'
            ).annotate(ejecutadas=Sum('tareas__horas'))
        )
        aprobadas = {a.pk: a for a in actividades_aprobadas([self.object])[self.object.pk]}
        porcentajes = porcentajes_de(list(aprobadas.values()))
        avance_total = ponderado(
            [(porcentajes[pk], a.horas_previstas) for pk, a in aprobadas.items()]
        )
        abierta = self.object.versiones.exists()
        horas = {}
        for actividad in actividades:
            # Una actividad añadida en una modificación aún no aprobada no tiene avance.
            aprobada = aprobadas.get(actividad.pk) if abierta else None
            actividad.aprobada = aprobada is not None
            actividad.avance = porcentajes.get(actividad.pk) if aprobada else None
            actividad.atrasada = aprobada is not None and atrasada(aprobada, actividad.avance)
            nombre = actividad.dimension.nombre
            horas[nombre] = horas.get(nombre, 0) + actividad.horas_previstas
        contexto.update(
            actividades=actividades,
            horas_por_dimension=sorted(horas.items()),
            horas_total=sum(horas.values()),
            avance_total=avance_total,
            puede_registrar=puede_escribir(self.request.user, self.object),
            # La agenda se abre con la primera versión aprobada (ver agenda.permisos).
            agenda_abierta=abierta,
            **_acciones(self.object, self.request.user),
        )
        return contexto


class MiPlanEditableMixin:
    """Pantallas que modifican un plan: solo su autor y solo si está en borrador o devuelto."""

    def buscar_plan(self):
        return get_object_or_404(Plan, pk=self.kwargs['pk'], profesor=self.request.user)

    def dispatch(self, request, *args, **kwargs):
        self.plan = self.buscar_plan()
        if not self.plan.editable or flujo.cerrado(self.plan):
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

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request, 'Tiene tareas, evidencias o avances registrados: no se puede borrar.'
            )
            return redirect(self.get_success_url())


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


class PasoDelPlanView(View):
    """Acción del circuito sobre un plan visible. Solo POST."""

    def post(self, request, pk):
        plan = get_object_or_404(planes_visibles(request.user), pk=pk)
        try:
            mensaje = self.ejecutar(plan, request.user, request.POST)
        except ValidationError as error:
            messages.error(request, ' '.join(error.messages))
        else:
            messages.success(request, mensaje)
        return redirect('planes:detalle', plan.pk)


class EnviarView(PasoDelPlanView):
    def ejecutar(self, plan, usuario, datos):
        flujo.enviar(plan, usuario)
        return 'Plan enviado a revisión.'


class DecidirView(PasoDelPlanView):
    def ejecutar(self, plan, usuario, datos):
        observaciones = datos.get('observaciones', '')
        if datos.get('decision') == 'aprobar':
            flujo.aprobar(plan, usuario, observaciones)
            return 'Plan aprobado.'
        if datos.get('decision') == 'devolver':
            flujo.devolver(plan, usuario, observaciones)
            return 'Plan devuelto.'
        raise ValidationError('Decisión no reconocida.')


class SolicitarModificacionView(PasoDelPlanView):
    def ejecutar(self, plan, usuario, datos):
        flujo.solicitar_modificacion(plan, usuario, datos.get('observaciones', ''))
        return 'Solicitud enviada.'


class DecidirModificacionView(PasoDelPlanView):
    def ejecutar(self, plan, usuario, datos):
        observaciones = datos.get('observaciones', '')
        if datos.get('decision') == 'autorizar':
            flujo.autorizar_modificacion(plan, usuario, observaciones)
            return 'Modificación autorizada.'
        if datos.get('decision') == 'rechazar':
            flujo.rechazar_modificacion(plan, usuario, observaciones)
            return 'Modificación no autorizada.'
        raise ValidationError('Decisión no reconocida.')


class BandejaView(ListView):
    """Planes que esperan una decisión de quien consulta."""

    template_name = 'planes/bandeja.html'
    context_object_name = 'planes'

    def get_queryset(self):
        candidatos = (
            planes_visibles(self.request.user)
            .filter(Q(estado=Plan.Estado.REVISION) | Q(modificacion_solicitada=True))
            .select_related('curso', 'departamento__facultad', 'profesor')
        )
        lista = []
        for plan in candidatos:
            persona = flujo.aprobador(plan)
            if persona and persona.pk == self.request.user.pk:
                lista.append(plan)
        return lista

    def get_context_data(self, **kwargs):
        return super().get_context_data(evaluaciones=pendientes(self.request.user), **kwargs)


class VersionView(DetailView):
    template_name = 'planes/version.html'
    context_object_name = 'version'

    def get_queryset(self):
        return VersionPlan.objects.filter(
            plan__in=planes_visibles(self.request.user)
        ).select_related('plan__curso', 'plan__profesor', 'aprobada_por')

    def get_context_data(self, **kwargs):
        # La copia guarda texto; se convierte para mostrarlo en el formato del idioma.
        actividades = [
            {
                **a,
                'horas_previstas': Decimal(a['horas_previstas']),
                'fecha_limite': date.fromisoformat(a['fecha_limite']),
            }
            for a in self.object.contenido['actividades']
        ]
        return super().get_context_data(actividades=actividades, **kwargs)
