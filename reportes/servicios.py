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


def actividades_con_situacion(actividades):
    """Añade `estado_actual`: el estado del último avance (None si no tiene)."""
    from django.db.models import OuterRef, Subquery

    from seguimiento.models import AvanceActividad

    ultimo = AvanceActividad.objects.filter(actividad=OuterRef('pk')).order_by(
        '-fecha', '-creado', '-pk'
    )
    return actividades.annotate(estado_actual=Subquery(ultimo.values('estado')[:1]))


def filtro_situacion(situacion, hoy):
    """Condición sobre `estado_actual` para cada situación de la búsqueda."""
    no_cumplida = Q(estado_actual__isnull=True) | Q(estado_actual__in=['no_iniciada', 'en_proceso'])
    return {
        'atrasada': Q(fecha_limite__lt=hoy) & no_cumplida,
        'sin_avances': Q(estado_actual__isnull=True),
        'no_iniciada': Q(estado_actual='no_iniciada'),
        'en_proceso': Q(estado_actual='en_proceso'),
        'cumplida': Q(estado_actual='cumplida'),
    }[situacion]
