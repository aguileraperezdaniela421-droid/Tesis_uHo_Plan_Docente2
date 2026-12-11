from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from catalogos.models import Semestre
from planes import flujo as flujo_planes
from planes.permisos import planes_visibles
from seguimiento.servicios import resumen_plan

from . import flujo
from .forms import AutoevaluacionForm, EvaluacionForm
from .models import Autoevaluacion, CierreAnual, EvaluacionParcial


def _plan(usuario, pk):
    """El plan, si esta persona puede verlo; si no, 404."""
    return get_object_or_404(
        planes_visibles(usuario).select_related('curso', 'profesor', 'departamento'), pk=pk
    )


def _es_evaluador(plan, usuario):
    persona = flujo_planes.aprobador(plan)
    return persona is not None and persona.pk == usuario.pk


class PanelView(View):
    """Autoevaluaciones, evaluaciones parciales y cierre anual de un plan."""

    def get(self, request, pk):
        plan = _plan(request.user, pk)
        hoy = timezone.localdate()
        con_version = plan.versiones.exists()
        es_autor = plan.profesor_id == request.user.pk
        evaluador = _es_evaluador(plan, request.user)
        autoevaluaciones = {a.semestre_id: a for a in plan.autoevaluaciones.all()}
        evaluaciones = {
            e.semestre_id: e
            for e in plan.evaluaciones.select_related('resultado', 'evaluador', 'version')
        }
        filas = []
        for semestre in plan.curso.semestres.order_by('numero'):
            evaluacion = evaluaciones.get(semestre.pk)
            filas.append({
                'semestre': semestre,
                'autoevaluacion': autoevaluaciones.get(semestre.pk),
                'evaluacion': evaluacion,
                'puede_autoevaluar': es_autor and con_version and not evaluacion
                and flujo.plazo_abierto(semestre, hoy),
                'puede_evaluar': evaluador and con_version and not evaluacion
                and semestre.evaluacion_apertura <= hoy,
            })
        cierre = CierreAnual.objects.filter(plan=plan).select_related(
            'resultado', 'evaluador', 'version'
        ).first()
        completas = len(filas) >= 2 and all(f['evaluacion'] for f in filas)
        return render(request, 'evaluaciones/plan.html', {
            'plan': plan,
            'filas': filas,
            'cierre': cierre,
            'puede_cerrar': evaluador and completas and cierre is None,
            'evaluador': flujo_planes.aprobador(plan),
        })


class FormularioMixin(View):
    """Pantallas con un formulario que delega en `flujo`; muestra sus motivos de rechazo."""

    template_name = ''
    form_class = None

    def preparar(self, request, pk, numero=None):
        self.plan = _plan(request.user, pk)
        self.semestre = (
            get_object_or_404(Semestre, curso=self.plan.curso_id, numero=numero)
            if numero is not None else None
        )

    def inicial(self):
        return {}

    def contexto(self):
        return {}

    def mostrar(self, form):
        return render(self.request, self.template_name, {
            'plan': self.plan, 'semestre': self.semestre, 'form': form, **self.contexto(),
        })

    def get(self, request, pk, numero=None):
        self.preparar(request, pk, numero)
        return self.mostrar(self.form_class(initial=self.inicial()))

    def post(self, request, pk, numero=None):
        self.preparar(request, pk, numero)
        form = self.form_class(request.POST)
        if form.is_valid():
            try:
                self.guardar(form.cleaned_data)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, self.mensaje)
                return redirect('evaluaciones:plan', pk=self.plan.pk)
        return self.mostrar(form)


class AutoevaluarView(FormularioMixin):
    template_name = 'evaluaciones/autoevaluar.html'
    form_class = AutoevaluacionForm
    mensaje = 'Autoevaluación guardada.'

    def preparar(self, request, pk, numero=None):
        super().preparar(request, pk, numero)
        if self.plan.profesor_id != request.user.pk:
            raise PermissionDenied

    def inicial(self):
        actual = Autoevaluacion.objects.filter(plan=self.plan, semestre=self.semestre).first()
        return {'valoracion': actual.valoracion, 'dificultades': actual.dificultades} if actual else {}

    def guardar(self, datos):
        flujo.autoevaluar(
            self.plan, self.semestre, self.request.user, datos['valoracion'], datos['dificultades']
        )


class EvaluacionMixin(FormularioMixin):
    form_class = EvaluacionForm

    def preparar(self, request, pk, numero=None):
        super().preparar(request, pk, numero)
        if not _es_evaluador(self.plan, request.user):
            raise PermissionDenied

    def contexto(self):
        filas, total, _ = resumen_plan(self.plan)
        return {'filas': filas, 'avance_total': total}


class EvaluarView(EvaluacionMixin):
    template_name = 'evaluaciones/evaluar.html'
    mensaje = 'Evaluación registrada.'

    def contexto(self):
        return {
            **super().contexto(),
            'autoevaluacion': Autoevaluacion.objects.filter(
                plan=self.plan, semestre=self.semestre
            ).first(),
            'fuera_de_plazo': timezone.localdate() > self.semestre.evaluacion_cierre,
        }

    def guardar(self, datos):
        flujo.evaluar(
            self.plan, self.semestre, self.request.user,
            datos['resultado'], datos['observaciones'], datos['acuerdos'],
        )


class CerrarView(EvaluacionMixin):
    template_name = 'evaluaciones/cerrar.html'
    mensaje = 'Cierre anual registrado.'

    def contexto(self):
        return {
            **super().contexto(),
            'evaluaciones': EvaluacionParcial.objects.filter(plan=self.plan).select_related(
                'semestre', 'resultado', 'evaluador'
            ),
        }

    def guardar(self, datos):
        flujo.cerrar(
            self.plan, self.request.user,
            datos['resultado'], datos['observaciones'], datos['acuerdos'],
        )
