from datetime import date

from django.contrib.auth.mixins import UserPassesTestMixin
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.views import View
from django.db.models import Sum
from django.views.generic import ListView, TemplateView

from cuentas.permisos import consulta_ambito

from . import servicios
from django.utils import timezone

from planes.models import ActividadPlan, VersionPlan
from seguimiento.servicios import porcentaje, ultimos_avances

from catalogos.models import CursoAcademico
from planes.permisos import planes_visibles

from . import informes
from .exportar import TIPOS, a_pdf, a_xlsx, descarga

from .forms import BusquedaActividadesForm, BusquedaPlanesForm, curso_por_defecto


def curso_elegido(request):
    """El curso pedido en `?curso=`, si es un identificador válido; si no, None."""
    valor = request.GET.get('curso', '')
    return CursoAcademico.objects.filter(pk=valor).first() if valor.isdigit() else None


class ConsultaMixin(UserPassesTestMixin):
    """Solo quien consulta planes de otros; los datos salen siempre de su ámbito."""

    def test_func(self):
        return consulta_ambito(self.request.user)

    def filtros(self):
        consulta = self.request.GET.copy()
        consulta.pop('page', None)
        consulta.pop('formato', None)
        return consulta.urlencode()


class BuscarPlanesView(ConsultaMixin, ListView):
    template_name = 'reportes/planes.html'
    context_object_name = 'planes'
    paginate_by = 25

    def get_queryset(self):
        ambito = servicios.planes_del_ambito(self.request.user)
        self.form = BusquedaPlanesForm(self.request.GET or None, planes=ambito)
        if self.request.GET and not self.form.is_valid():
            return ambito.none()
        planes = self.form.filtrar(ambito) if self.form.is_bound else ambito
        return planes.select_related(
            'profesor', 'curso', 'departamento__facultad'
        ).annotate(horas=Sum('actividades__horas_previstas')).order_by(
            '-curso__inicio', 'departamento__nombre', 'profesor__first_name', 'profesor__username'
        )

    @staticmethod
    def completar(planes):
        planes = list(planes)
        avances = servicios.avances_de_planes(planes)
        for plan in planes:
            plan.avance = avances[plan.pk]
        return planes

    def get(self, request, *args, **kwargs):
        if request.GET.get('formato') == 'xlsx':
            tabla = informes.tabla_planes(self.completar(self.get_queryset()))
            return descarga(a_xlsx([tabla]), 'busqueda de planes', 'xlsx')
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(
            planes=self.completar(contexto['planes']), form=self.form, filtros=self.filtros()
        )
        return contexto


class BuscarActividadesView(ConsultaMixin, ListView):
    template_name = 'reportes/actividades.html'
    context_object_name = 'actividades'
    paginate_by = 25

    def get_queryset(self):
        ambito = servicios.planes_del_ambito(self.request.user)
        self.form = BusquedaActividadesForm(self.request.GET or None, planes=ambito)
        actividades = servicios.actividades_con_situacion(
            ActividadPlan.objects.filter(plan__in=ambito)
        )
        if self.request.GET and not self.form.is_valid():
            return actividades.none()
        if self.form.is_bound:
            actividades = self.form.filtrar(actividades)
        return actividades.select_related(
            'dimension', 'plan__profesor', 'plan__curso', 'plan__departamento'
        ).annotate(ejecutadas=Sum('tareas__horas')).order_by(
            'fecha_limite', 'plan__profesor__username', 'pk'
        )

    @staticmethod
    def completar(actividades):
        actividades = list(actividades)
        vigentes = ultimos_avances(actividades)
        hoy = timezone.localdate()
        aprobados = set(
            VersionPlan.objects.filter(plan__in={a.plan_id for a in actividades})
            .values_list('plan', flat=True)
        )
        for actividad in actividades:
            actividad.avance = porcentaje(actividad, vigentes.get(actividad.pk))
            actividad.atrasada = (
                actividad.plan_id in aprobados and actividad.fecha_limite < hoy
                and actividad.estado_actual != 'cumplida'
            )
        return actividades

    def get(self, request, *args, **kwargs):
        if request.GET.get('formato') == 'xlsx':
            tabla = informes.tabla_actividades(self.completar(self.get_queryset()))
            return descarga(a_xlsx([tabla]), 'busqueda de actividades', 'xlsx')
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto.update(
            actividades=self.completar(contexto['actividades']), form=self.form,
            filtros=self.filtros(),
        )
        return contexto


class TableroView(ConsultaMixin, TemplateView):
    template_name = 'reportes/tablero.html'

    def get_context_data(self, **kwargs):
        curso = curso_elegido(self.request)
        curso = curso or curso_por_defecto()
        datos = servicios.tablero(self.request.user, curso) if curso else None
        return super().get_context_data(
            datos=datos, cursos=CursoAcademico.objects.all(), curso=curso,
            agrupaciones=[('departamento', 'departamento'), ('sede', 'sede')], **kwargs
        )


def exportar(titulo, subtitulo, tablas, notas, nombre, formato):
    if formato == 'pdf':
        return descarga(a_pdf(titulo, subtitulo, tablas, notas), nombre, formato)
    return descarga(a_xlsx(tablas), nombre, formato)


def _fecha(texto):
    try:
        return date.fromisoformat(texto) if texto else None
    except ValueError:
        return None


class InformePlanMixin(View):
    """Informes de un plan: los descarga quien puede ver ese plan."""

    informe = None
    prefijo = ''

    def get(self, request, pk, formato):
        if formato not in TIPOS:
            raise Http404
        plan = get_object_or_404(
            planes_visibles(request.user).select_related(
                'profesor', 'curso', 'departamento__facultad'
            ),
            pk=pk,
        )
        titulo, subtitulo, tablas, notas = self.contenido(plan)
        nombre = f'{self.prefijo} {plan.curso} {plan.profesor.get_username()}'
        return exportar(titulo, subtitulo, tablas, notas, nombre, formato)


class InformePlanView(InformePlanMixin):
    prefijo = 'plan'

    def contenido(self, plan):
        return informes.informe_plan(plan)


class InformeAgendaView(InformePlanMixin):
    prefijo = 'agenda'

    def contenido(self, plan):
        return informes.informe_agenda(
            plan, _fecha(self.request.GET.get('desde')), _fecha(self.request.GET.get('hasta'))
        )


class InformeEvaluacionesView(InformePlanMixin):
    prefijo = 'evaluaciones'

    def contenido(self, plan):
        return informes.informe_evaluaciones(plan)


class InformeConsolidadoView(ConsultaMixin, View):
    """Informe por sede o por departamento del ámbito de quien consulta (RF-52)."""

    def get(self, request, formato):
        if formato not in TIPOS:
            raise Http404
        curso = curso_elegido(request)
        curso = curso or curso_por_defecto()
        if curso is None:
            raise Http404
        agrupar = 'sede' if request.GET.get('agrupar') == 'sede' else 'departamento'
        titulo, subtitulo, tablas, notas = informes.informe_consolidado(request.user, curso, agrupar)
        return exportar(titulo, subtitulo, tablas, notas, f'consolidado {agrupar} {curso}', formato)
