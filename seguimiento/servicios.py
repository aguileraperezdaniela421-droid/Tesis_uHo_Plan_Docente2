"""Cálculo del avance por actividad, por dimensión y del plan completo.

- Siempre sobre la **versión aprobada vigente**: durante una modificación sin aprobar no cuentan
  las actividades nuevas, ni las borradas dejan de contar, ni valen las horas o metas cambiadas.
- Actividad: cantidad lograda ÷ cantidad meta (máximo 100 %) si ambas existen; si no, según el
  estado declarado. Sin avances, 0 %. La meta es la que regía al registrar el avance.
- Dimensión y plan: promedio ponderado por las horas previstas (simple si suman 0).
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from planes.models import ActividadPlan, VersionPlan

from .models import AvanceActividad

CIEN = Decimal('100')
CERO = Decimal('0')
PORCENTAJE_ESTADO = {
    AvanceActividad.Estado.NO_INICIADA: CERO,
    AvanceActividad.Estado.EN_PROCESO: Decimal('50'),
    AvanceActividad.Estado.CUMPLIDA: CIEN,
}


@dataclass
class FilaDimension:
    nombre: str
    previstas: Decimal
    ejecutadas: Decimal
    avance: Decimal | None


@dataclass
class ActividadAprobada:
    """Una actividad tal como figura en la versión aprobada vigente del plan."""

    pk: int
    plan_id: int
    dimension: str
    descripcion: str
    horas_previstas: Decimal
    meta_cantidad: Decimal | None
    fecha_limite: date
    ejecutadas: Decimal
    # False si se borró en una modificación aún sin aprobar (sigue contando, sin avance).
    existe: bool = True


def _ids(elementos):
    return [getattr(elemento, 'pk', elemento) for elemento in elementos]


def actividades_aprobadas(planes):
    """{id de plan: [ActividadAprobada]} para varios planes, con pocas consultas."""
    ids_planes = _ids(planes)
    versiones = {}
    for version in VersionPlan.objects.filter(plan__in=ids_planes).order_by('plan_id', '-numero'):
        versiones.setdefault(version.plan_id, version)
    vivas = {}
    for actividad in (
        ActividadPlan.objects.filter(plan__in=ids_planes).select_related('dimension')
        .annotate(ejecutadas=Sum('tareas__horas'))
    ):
        vivas.setdefault(actividad.plan_id, {})[actividad.pk] = actividad
    resultado = {}
    for plan_id in ids_planes:
        propias = vivas.get(plan_id, {})
        version = versiones.get(plan_id)
        entradas = (version.contenido or {}).get('actividades') if version else None
        if entradas is None:  # Sin versión (o copia antigua sin detalle): valen las actuales.
            resultado[plan_id] = [
                ActividadAprobada(
                    a.pk, plan_id, a.dimension.nombre, a.descripcion, a.horas_previstas,
                    a.meta_cantidad, a.fecha_limite, a.ejecutadas or CERO,
                )
                for a in propias.values()
            ]
            continue
        lista = []
        for entrada in entradas:
            viva = propias.get(entrada['id'])
            if 'meta_cantidad' in entrada:
                meta = Decimal(entrada['meta_cantidad']) if entrada['meta_cantidad'] else None
            else:
                meta = viva.meta_cantidad if viva else None
            lista.append(ActividadAprobada(
                entrada['id'], plan_id, entrada['dimension'], entrada['descripcion'],
                Decimal(entrada['horas_previstas']), meta,
                date.fromisoformat(entrada['fecha_limite']),
                (viva.ejecutadas or CERO) if viva else CERO, existe=viva is not None,
            ))
        resultado[plan_id] = lista
    return resultado


def ultimos_avances(actividades):
    """El avance vigente de cada actividad (el de fecha más reciente), en una sola consulta."""
    vigentes = {}
    avances = AvanceActividad.objects.filter(actividad__in=_ids(actividades)).order_by(
        'actividad_id', '-fecha', '-creado', '-pk'
    )
    for avance in avances:
        vigentes.setdefault(avance.actividad_id, avance)
    return vigentes


def porcentaje(actividad, avance):
    if avance is None:
        return CERO
    # La meta que regía al registrar el avance; los registros sin ella usan la de la actividad.
    meta = avance.meta_cantidad if avance.meta_cantidad is not None else actividad.meta_cantidad
    if meta and avance.cantidad is not None:
        return min(avance.cantidad / meta * CIEN, CIEN)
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


def porcentajes_de(aprobadas):
    vigentes = ultimos_avances(aprobadas)
    return {a.pk: porcentaje(a, vigentes.get(a.pk)) for a in aprobadas}


def resumen_plan(plan):
    """Filas por dimensión, avance total y porcentaje por actividad de la versión aprobada."""
    aprobadas = actividades_aprobadas([plan])[plan.pk]
    porcentajes = porcentajes_de(aprobadas)
    grupos = {}
    for actividad in aprobadas:
        grupos.setdefault(actividad.dimension, []).append(actividad)
    filas = [
        FilaDimension(
            nombre=nombre,
            previstas=sum((a.horas_previstas for a in grupo), CERO),
            ejecutadas=sum((a.ejecutadas for a in grupo), CERO),
            avance=ponderado([(porcentajes[a.pk], a.horas_previstas) for a in grupo]),
        )
        for nombre, grupo in sorted(grupos.items())
    ]
    total = ponderado([(porcentajes[a.pk], a.horas_previstas) for a in aprobadas])
    return filas, total, porcentajes
