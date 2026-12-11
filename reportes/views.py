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

from planes.models import ActividadPlan
from seguimiento.servicios import porcentaje, ultimos_avances

from catalogos.models import CursoAcademico
from planes.permisos import planes_visibles

from . import informes
from .exportar import TIPOS, a_pdf, a_xlsx, descarga

from .forms import BusquedaActividadesForm, BusquedaPlanesForm, curso_por_defecto


class ConsultaMixin(UserPassesTestMixin):
    """Solo quien consulta planes de otros; los datos salen siempre de su ámbito."""

    def test_func(self):
        return consulta_ambito(self.request.user)

    def filtros(self):
        consulta = self.request.GET.copy()
        consulta.pop('page', None)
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

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        pagina = list(contexto['planes'])
        avances = servicios.avances_de_planes(pagina)
        for plan in pagina:
            plan.avance = avances[plan.pk]
        contexto.update(planes=pagina, form=self.form, filtros=self.filtros())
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

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        pagina = list(contexto['actividades'])
        vigentes = ultimos_avances(pagina)
        hoy = timezone.localdate()
        for actividad in pagina:
            actividad.avance = porcentaje(actividad, vigentes.get(actividad.pk))
            actividad.atrasada = actividad.fecha_limite < hoy and actividad.estado_actual != 'cumplida'
        contexto.update(actividades=pagina, form=self.form, filtros=self.filtros())
        return contexto


class TableroView(ConsultaMixin, TemplateView):
    template_name = 'reportes/tablero.html'

    def get_context_data(self, **kwargs):
        curso = CursoAcademico.objects.filter(pk=self.request.GET.get('curso') or None).first()
        curso = curso or curso_por_defecto()
        datos = servicios.tablero(self.request.user, curso) if curso else None
        return super().get_context_data(
            datos=datos, cursos=CursoAcademico.objects.all(), curso=curso, **kwargs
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
