"""Consultas por ámbito: siempre parten de los planes que la persona puede ver."""
from decimal import Decimal

from django.db.models import Q

from planes.models import ActividadPlan
from planes.permisos import planes_visibles
from seguimiento.servicios import ponderado, porcentaje, ultimos_avances


def planes_del_ambito(usuario):
    """Planes de otras personas que puede consultar (nunca borradores ajenos ni el propio)."""
    return planes_visibles(usuario).exclude(profesor=usuario)


def buscar_texto_persona(texto):
    return (
        Q(profesor__first_name__icontains=texto)
        | Q(profesor__last_name__icontains=texto)
        | Q(profesor__username__icontains=texto)
    )


def avances_de_planes(planes):
    """Avance total de cada plan, en dos consultas para toda la lista."""
    ids = [plan.pk for plan in planes]
    actividades = list(ActividadPlan.objects.filter(plan__in=ids))
    vigentes = ultimos_avances(actividades)
    pares = {}
    for actividad in actividades:
        valor = porcentaje(actividad, vigentes.get(actividad.pk))
        pares.setdefault(actividad.plan_id, []).append((valor, actividad.horas_previstas))
    return {pk: ponderado(pares.get(pk, [])) for pk in ids}


CERO = Decimal('0')
