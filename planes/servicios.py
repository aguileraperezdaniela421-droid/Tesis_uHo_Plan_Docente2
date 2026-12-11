"""Copia de actividades desde una plantilla o desde un plan anterior."""
from django.db import transaction

from catalogos.models import Plantilla

from .models import ActividadPlan, Plan


@transaction.atomic
def crear_plan(profesor, curso):
    """Crea el borrador con las actividades de la plantilla de su categoría."""
    perfil = profesor.perfil_docente
    plan = Plan.objects.create(profesor=profesor, curso=curso, departamento=perfil.departamento)
    plantilla = Plantilla.objects.filter(categoria=perfil.categoria, activo=True).first()
    if plantilla:
        actividades = plantilla.actividades.filter(dimension__activo=True).select_related('tipo')
        for modelo in actividades:
            ActividadPlan.objects.create(
                plan=plan,
                dimension=modelo.dimension,
                tipo=modelo.tipo if modelo.tipo and modelo.tipo.activo else None,
                descripcion=modelo.descripcion,
                horas_previstas=modelo.horas_previstas,
                fecha_limite=curso.fin,
            )
    return plan


def plan_anterior(plan):
    return (
        Plan.objects.filter(profesor=plan.profesor, curso__inicio__lt=plan.curso.inicio)
        .order_by('-curso__inicio')
        .first()
    )


def actividades_copiables(plan):
    anterior = plan_anterior(plan)
    if anterior is None:
        return ActividadPlan.objects.none()
    return anterior.actividades.filter(dimension__activo=True).select_related(
        'dimension', 'tipo', 'indicador'
    )


@transaction.atomic
def copiar_actividades(plan, actividades):
    """Copia al plan las actividades que aún no tenga. Devuelve cuántas copió."""
    existentes = set(plan.actividades.values_list('dimension_id', 'descripcion'))
    copiadas = 0
    for origen in actividades:
        if (origen.dimension_id, origen.descripcion) in existentes:
            continue
        indicador = origen.indicador if origen.indicador and origen.indicador.activo else None
        ActividadPlan.objects.create(
            plan=plan,
            dimension=origen.dimension,
            tipo=origen.tipo if origen.tipo and origen.tipo.activo else None,
            descripcion=origen.descripcion,
            objetivo=origen.objetivo,
            resultado_previsto=origen.resultado_previsto,
            indicador=indicador,
            indicador_texto=origen.indicador_texto,
            meta=origen.meta,
            meta_cantidad=origen.meta_cantidad,
            horas_previstas=origen.horas_previstas,
            fecha_limite=plan.curso.fin,
        )
        existentes.add((origen.dimension_id, origen.descripcion))
        copiadas += 1
    return copiadas


def version_vigente(plan):
    """Última versión aprobada del plan, o None si nunca se aprobó."""
    return plan.versiones.order_by('-numero').first()


def actividades_de_version(version):
    """Actividades guardadas en la versión ({id: datos}), o None si no hay versión o si la versión
    no guarda su detalle (copias antiguas): en ese caso valen las actividades actuales."""
    if version is None:
        return None
    entradas = (version.contenido or {}).get('actividades')
    if entradas is None:
        return None
    return {entrada['id']: entrada for entrada in entradas}


def actividad_aprobada(actividad):
    """¿La actividad forma parte de la versión aprobada vigente? Sin versión, cualquiera vale."""
    aprobadas = actividades_de_version(version_vigente(actividad.plan))
    return aprobadas is None or actividad.pk in aprobadas


def meta_aprobada(actividad):
    """Cantidad meta de la actividad según la versión aprobada vigente (la actual si no consta)."""
    from decimal import Decimal

    entrada = (actividades_de_version(version_vigente(actividad.plan)) or {}).get(actividad.pk)
    if entrada is None or 'meta_cantidad' not in entrada:
        return actividad.meta_cantidad
    return Decimal(entrada['meta_cantidad']) if entrada['meta_cantidad'] is not None else None
