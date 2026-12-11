"""Evaluaciones que esperan a una persona."""
from django.urls import reverse
from django.utils import timezone

from planes import flujo as flujo_planes
from planes.permisos import planes_visibles


def pendientes(usuario):
    """Pares (plan, qué falta, enlace) que le toca evaluar o cerrar a esta persona."""
    hoy = timezone.localdate()
    candidatos = (
        planes_visibles(usuario)
        .filter(versiones__isnull=False, cierre__isnull=True)
        .exclude(profesor=usuario)
        .distinct()
        .select_related('curso', 'departamento', 'profesor')
        .prefetch_related('curso__semestres', 'evaluaciones')
    )
    lista = []
    for plan in candidatos:
        persona = flujo_planes.aprobador(plan)
        if persona is None or persona.pk != usuario.pk:
            continue
        evaluados = {e.semestre_id for e in plan.evaluaciones.all()}
        semestres = list(plan.curso.semestres.all())
        for semestre in sorted(semestres, key=lambda s: s.numero):
            if semestre.pk not in evaluados and semestre.evaluacion_apertura <= hoy:
                lista.append((
                    plan, f'Evaluar el {semestre.get_numero_display().lower()}',
                    reverse('evaluaciones:evaluar', args=[plan.pk, semestre.numero]),
                ))
        if len(semestres) >= 2 and all(s.pk in evaluados for s in semestres):
            lista.append((plan, 'Cierre anual', reverse('evaluaciones:cerrar', args=[plan.pk])))
    return lista
