"""Reglas de la evaluación del plan.

`ValidationError` indica que la operación no procede y `PermissionDenied` que esa persona no puede
hacerla. Evalúa quien aprueba el plan (`planes.flujo.aprobador`), nunca su autor. El sistema no
calcula el resultado: lo decide el evaluador; el avance se guarda solo como referencia.
"""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from planes import flujo as flujo_planes
from planes.models import Plan
from seguimiento.servicios import resumen_plan

from .models import Autoevaluacion, CierreAnual, EvaluacionParcial


MENSAJE_EVALUADO = 'Ese semestre ya fue evaluado: no admite cambios.'


def plazo_abierto(semestre, hoy=None):
    hoy = hoy or timezone.localdate()
    return semestre.evaluacion_apertura <= hoy <= semestre.evaluacion_cierre


def semestre_evaluado(plan, fecha):
    """¿La fecha cae en un semestre ya evaluado y no es posterior al día de esa evaluación?

    Si se evalúa antes de que acabe el semestre, los días que quedan siguen abiertos.
    """
    return EvaluacionParcial.objects.filter(
        plan=plan, semestre__inicio__lte=fecha, semestre__fin__gte=fecha,
        fecha__date__gte=fecha,
    ).exists()


def _bloquear(plan):
    Plan.objects.select_for_update().get(pk=plan.pk)


def _ultima_version(plan):
    version = plan.versiones.order_by('-numero').first()
    if version is None:
        raise ValidationError('El plan aún no tiene una versión aprobada.')
    return version


def _exigir_semestre_del_curso(plan, semestre):
    if semestre.curso_id != plan.curso_id:
        raise ValidationError('Ese semestre no pertenece al curso del plan.')


def _exigir_evaluador(plan, usuario):
    persona = flujo_planes.aprobador(plan)
    if persona is None or persona.pk != usuario.pk:
        raise PermissionDenied


def _exigir_texto(texto, mensaje):
    if not (texto or '').strip():
        raise ValidationError(mensaje)


def _exigir_resultado(resultado):
    if resultado is None or not resultado.activo:
        raise ValidationError('Elija un resultado vigente de la escala.')


def _avance(plan):
    return resumen_plan(plan)[1]


def autoevaluar(plan, semestre, usuario, valoracion, dificultades=''):
    if plan.profesor_id != usuario.pk:
        raise PermissionDenied
    with transaction.atomic():
        _bloquear(plan)
        _ultima_version(plan)
        _exigir_semestre_del_curso(plan, semestre)
        if EvaluacionParcial.objects.filter(plan=plan, semestre=semestre).exists():
            raise ValidationError('El semestre ya fue evaluado: la autoevaluación no cambia.')
        if not plazo_abierto(semestre):
            raise ValidationError(
                f'La autoevaluación se registra del {semestre.evaluacion_apertura:%d/%m/%Y} '
                f'al {semestre.evaluacion_cierre:%d/%m/%Y}.'
            )
        _exigir_texto(valoracion, 'Escriba la valoración del semestre.')
        autoevaluacion, _ = Autoevaluacion.objects.update_or_create(
            plan=plan, semestre=semestre,
            defaults={'valoracion': valoracion.strip(), 'dificultades': dificultades.strip()},
        )
    return autoevaluacion


def evaluar(plan, semestre, usuario, resultado, observaciones, acuerdos=''):
    _exigir_evaluador(plan, usuario)
    hoy = timezone.localdate()
    with transaction.atomic():
        _bloquear(plan)
        version = _ultima_version(plan)
        _exigir_semestre_del_curso(plan, semestre)
        if EvaluacionParcial.objects.filter(plan=plan, semestre=semestre).exists():
            raise ValidationError('Ese semestre ya fue evaluado.')
        if hoy < semestre.evaluacion_apertura:
            raise ValidationError(
                f'La evaluación se abre el {semestre.evaluacion_apertura:%d/%m/%Y}.'
            )
        _exigir_resultado(resultado)
        _exigir_texto(observaciones, 'Escriba las observaciones de la evaluación.')
        return EvaluacionParcial.objects.create(
            plan=plan, semestre=semestre, version=version, resultado=resultado,
            observaciones=observaciones.strip(), acuerdos=acuerdos.strip(),
            avance=_avance(plan), evaluador=usuario,
            fuera_de_plazo=hoy > semestre.evaluacion_cierre,
        )


def cerrar(plan, usuario, resultado, observaciones, acuerdos=''):
    _exigir_evaluador(plan, usuario)
    with transaction.atomic():
        _bloquear(plan)
        version = _ultima_version(plan)
        if CierreAnual.objects.filter(plan=plan).exists():
            raise ValidationError('El plan ya tiene el cierre anual.')
        semestres = plan.curso.semestres.count()
        evaluados = plan.evaluaciones.count()
        if semestres < 2 or evaluados < semestres:
            raise ValidationError('El cierre anual exige las evaluaciones de los dos semestres.')
        _exigir_resultado(resultado)
        _exigir_texto(observaciones, 'Escriba las observaciones del cierre anual.')
        return CierreAnual.objects.create(
            plan=plan, version=version, resultado=resultado,
            observaciones=observaciones.strip(), acuerdos=acuerdos.strip(),
            avance=_avance(plan), evaluador=usuario,
        )
