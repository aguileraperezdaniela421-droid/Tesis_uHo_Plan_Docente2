"""Cálculo del avance por actividad, por dimensión y del plan completo.

- Actividad: cantidad lograda ÷ cantidad meta (máximo 100 %) si ambas existen; si no, según el
  estado declarado. Sin avances, 0 %.
- Dimensión y plan: promedio ponderado por las horas previstas (simple si suman 0).
"""
from dataclasses import dataclass
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from .models import AvanceActividad

CIEN = Decimal('100')
PORCENTAJE_ESTADO = {
    AvanceActividad.Estado.NO_INICIADA: Decimal('0'),
    AvanceActividad.Estado.EN_PROCESO: Decimal('50'),
    AvanceActividad.Estado.CUMPLIDA: CIEN,
}


@dataclass
class FilaDimension:
    nombre: str
    previstas: Decimal
    ejecutadas: Decimal
    avance: Decimal | None


def ultimos_avances(actividades):
    """El avance vigente de cada actividad (el de fecha más reciente), en una sola consulta."""
    vigentes = {}
    avances = AvanceActividad.objects.filter(actividad__in=actividades).order_by(
        'actividad_id', '-fecha', '-creado', '-pk'
    )
    for avance in avances:
        vigentes.setdefault(avance.actividad_id, avance)
    return vigentes


def porcentaje(actividad, avance):
    if avance is None:
        return Decimal('0')
    if actividad.meta_cantidad and avance.cantidad is not None:
        return min(avance.cantidad / actividad.meta_cantidad * CIEN, CIEN)
    return PORCENTAJE_ESTADO[avance.estado]


def atrasada(actividad, avance, hoy=None):
    """Fecha límite vencida sin haber llegado al 100 %."""
    hoy = hoy or timezone.localdate()
    return actividad.fecha_limite < hoy and avance < CIEN


def ponderado(pares):
    """Promedio de (porcentaje, horas previstas) ponderado por las horas."""
    if not pares:
        return None
    horas = sum(peso for _, peso in pares)
    if not horas:
        return sum(valor for valor, _ in pares) / len(pares)
    return sum(valor * peso for valor, peso in pares) / horas


def resumen_plan(plan):
    """Filas por dimensión, avance total y porcentaje por actividad."""
    actividades = list(
        plan.actividades.select_related('dimension').annotate(ejecutadas=Sum('tareas__horas'))
    )
    vigentes = ultimos_avances(actividades)
    porcentajes = {a.pk: porcentaje(a, vigentes.get(a.pk)) for a in actividades}
    grupos = {}
    for actividad in actividades:
        grupos.setdefault(actividad.dimension.nombre, []).append(actividad)
    filas = [
        FilaDimension(
            nombre=nombre,
            previstas=sum((a.horas_previstas for a in grupo), Decimal('0')),
            ejecutadas=sum((a.ejecutadas or Decimal('0') for a in grupo), Decimal('0')),
            avance=ponderado([(porcentajes[a.pk], a.horas_previstas) for a in grupo]),
        )
        for nombre, grupo in sorted(grupos.items())
    ]
    total = ponderado([(porcentajes[a.pk], a.horas_previstas) for a in actividades])
    return filas, total, porcentajes
