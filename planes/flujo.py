"""Circuito del plan: borrador -> revisión -> aprobado o devuelto, y modificaciones autorizadas.

Todas las reglas viven aquí; las vistas solo llaman a estas funciones. `ValidationError` indica
que la operación no procede y `PermissionDenied` que esa persona no puede hacerla.
"""
from functools import wraps

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from estructura.models import Jefatura, ResponsableFacultad, ResponsableSede

from .models import Decision, Plan, VersionPlan

Estado = Plan.Estado
Tipo = Decision.Tipo


def aprobador(plan):
    """Persona que hoy debe aprobar el plan, o None si no hay ninguna definida.

    Responsable de sede: nadie (pendiente de definir).
    Responsable de facultad: el responsable de la sede.
    Jefe de departamento: el responsable de la facultad.
    Resto de profesores: el jefe de su departamento.
    """
    autor = plan.profesor
    propia = plan.departamento
    if ResponsableSede.objects.vigentes().filter(usuario=autor).exists():
        return None

    facultades = ResponsableFacultad.objects.vigentes().filter(usuario=autor)
    cargo = (
        facultades.filter(facultad=propia.facultad_id).first() or facultades.first()
    )
    if cargo:
        persona = _titular(ResponsableSede.objects.filter(sede=cargo.facultad.sede_id))
    else:
        jefaturas = Jefatura.objects.vigentes().filter(usuario=autor)
        cargo = jefaturas.filter(departamento=propia).first() or jefaturas.first()
        if cargo:
            persona = cargo.departamento.facultad.responsable_en()
        else:
            persona = propia.jefe_en()
    return persona if persona and persona.pk != autor.pk else None


def _titular(cargos):
    cargo = cargos.vigentes().filter(usuario__is_active=True).select_related('usuario').first()
    return cargo.usuario if cargo else None


def _bloqueando_el_plan(funcion):
    """Ejecuta el paso en una transacción, con el plan bloqueado y recién leído."""

    @wraps(funcion)
    def envoltura(plan, *args, **kwargs):
        with transaction.atomic():
            Plan.objects.select_for_update().get(pk=plan.pk)
            plan.refresh_from_db()
            return funcion(plan, *args, **kwargs)

    return envoltura


def _exigir_autor(plan, usuario):
    if plan.profesor_id != usuario.pk:
        raise PermissionDenied


def _exigir_aprobador(plan, usuario):
    persona = aprobador(plan)
    if persona is None or persona.pk != usuario.pk:
        raise PermissionDenied


def _exigir_texto(texto, mensaje):
    if not texto.strip():
        raise ValidationError(mensaje)
    return texto.strip()


def _anotar(plan, tipo, autor, observaciones='', version=None):
    Decision.objects.create(
        plan=plan, tipo=tipo, autor=autor, observaciones=observaciones.strip(), version=version
    )


def impedimento_para_enviar(plan):
    """Motivo por el que el plan aún no puede enviarse, o cadena vacía."""
    if not plan.actividades.exists():
        return 'El plan no tiene actividades.'
    pendientes = plan.actividades.filter(resultado_previsto='').count()
    if pendientes:
        return f'Quedan actividades por completar: {pendientes}.'
    if aprobador(plan) is None:
        return (
            'No hay quién deba aprobar este plan. Pida al administrador que revise los '
            'nombramientos vigentes.'
        )
    return ''


@_bloqueando_el_plan
def enviar(plan, usuario):
    _exigir_autor(plan, usuario)
    if not plan.editable:
        raise ValidationError('El plan no está en un estado que permita enviarlo.')
    impedimento = impedimento_para_enviar(plan)
    if impedimento:
        raise ValidationError(impedimento)
    plan.estado = Estado.REVISION
    plan.save(update_fields=['estado'])
    _anotar(plan, Tipo.ENVIO, usuario)


def _contenido(plan):
    return {
        'departamento': str(plan.departamento),
        'actividades': [
            {
                'id': a.pk,
                'dimension': str(a.dimension),
                'tipo': str(a.tipo or ''),
                'descripcion': a.descripcion,
                'objetivo': a.objetivo,
                'resultado_previsto': a.resultado_previsto,
                'indicador': a.nombre_indicador,
                'meta': a.meta,
                'meta_cantidad': (
                    str(a.meta_cantidad) if a.meta_cantidad is not None else None
                ),
                'horas_previstas': str(a.horas_previstas),
                'fecha_limite': a.fecha_limite.isoformat(),
                # Tal como estaba al aprobar: una reimportación posterior no lo cambia.
                'superior': {
                    'codigo': a.actividad_superior.codigo,
                    'descripcion': a.actividad_superior.descripcion,
                } if a.actividad_superior_id else None,
            }
            for a in plan.actividades.select_related(
                'dimension', 'tipo', 'indicador', 'actividad_superior'
            )
        ],
    }


def _exigir_en_revision(plan):
    if plan.estado != Estado.REVISION:
        raise ValidationError('El plan no está en revisión.')


@_bloqueando_el_plan
def aprobar(plan, usuario, observaciones=''):
    _exigir_en_revision(plan)
    _exigir_aprobador(plan, usuario)
    ultima = plan.versiones.order_by('-numero').first()
    version = VersionPlan.objects.create(
        plan=plan,
        numero=ultima.numero + 1 if ultima else 1,
        aprobada_por=usuario,
        contenido=_contenido(plan),
    )
    plan.estado = Estado.APROBADO
    plan.save(update_fields=['estado'])
    _anotar(plan, Tipo.APROBACION, usuario, observaciones, version)


@_bloqueando_el_plan
def devolver(plan, usuario, observaciones):
    _exigir_en_revision(plan)
    _exigir_aprobador(plan, usuario)
    observaciones = _exigir_texto(observaciones, 'Para devolver el plan escriba las observaciones.')
    plan.estado = Estado.DEVUELTO
    plan.save(update_fields=['estado'])
    _anotar(plan, Tipo.DEVOLUCION, usuario, observaciones)


@_bloqueando_el_plan
def cerrado(plan):
    """¿El plan tiene el cierre anual? Desde entonces el año no admite cambios."""
    return hasattr(plan, 'cierre')


def _exigir_sin_cierre(plan):
    if cerrado(plan):
        raise ValidationError('El plan ya tiene el cierre anual: no admite modificaciones.')


def solicitar_modificacion(plan, usuario, motivo):
    _exigir_autor(plan, usuario)
    _exigir_sin_cierre(plan)
    if plan.estado != Estado.APROBADO or plan.modificacion_solicitada:
        raise ValidationError('No se puede solicitar una modificación en este momento.')
    motivo = _exigir_texto(motivo, 'Indique el motivo de la modificación.')
    if aprobador(plan) is None:
        raise ValidationError('No hay quién pueda autorizar la modificación.')
    plan.modificacion_solicitada = True
    plan.save(update_fields=['modificacion_solicitada'])
    _anotar(plan, Tipo.SOLICITUD, usuario, motivo)


def _exigir_solicitud(plan):
    if not plan.modificacion_solicitada:
        raise ValidationError('No hay ninguna modificación pendiente.')


@_bloqueando_el_plan
def autorizar_modificacion(plan, usuario, observaciones=''):
    _exigir_sin_cierre(plan)
    _exigir_solicitud(plan)
    _exigir_aprobador(plan, usuario)
    plan.estado = Estado.CAMBIOS
    plan.modificacion_solicitada = False
    plan.save(update_fields=['estado', 'modificacion_solicitada'])
    _anotar(plan, Tipo.AUTORIZACION, usuario, observaciones)


@_bloqueando_el_plan
def rechazar_modificacion(plan, usuario, observaciones):
    _exigir_solicitud(plan)
    _exigir_aprobador(plan, usuario)
    observaciones = _exigir_texto(observaciones, 'Explique por qué no se autoriza.')
    plan.modificacion_solicitada = False
    plan.save(update_fields=['modificacion_solicitada'])
    _anotar(plan, Tipo.RECHAZO, usuario, observaciones)
