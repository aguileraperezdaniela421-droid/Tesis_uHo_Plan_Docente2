"""Quién puede consultar cada plan.

- El profesor ve y edita los suyos.
- Los demás solo consultan planes ya enviados (nunca borradores):
  los de los departamentos de su ámbito y, si responden por una facultad,
  los de los jefes de departamento de ella.
"""
from django.db.models import Q

from cuentas.permisos import departamentos_visibles
from estructura.models import Jefatura

from .models import Plan


def planes_visibles(usuario):
    if not (usuario.is_authenticated and usuario.is_active):
        return Plan.objects.none()
    facultades = usuario.facultades_a_cargo.vigentes().values('facultad')
    jefes = Jefatura.objects.vigentes().filter(departamento__facultad__in=facultades)
    de_otros = Q(departamento__in=departamentos_visibles(usuario)) | Q(
        profesor__in=jefes.values('usuario')
    )
    return Plan.objects.filter(
        Q(profesor=usuario) | (de_otros & ~Q(estado=Plan.Estado.BORRADOR))
    )
