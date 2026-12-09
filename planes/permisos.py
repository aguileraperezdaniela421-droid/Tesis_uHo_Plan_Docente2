"""Quién puede consultar cada plan.

- El profesor ve y edita los suyos.
- Los demás solo consultan planes ya enviados (nunca borradores):
  los de los departamentos de su ámbito y, si responden por una facultad,
  los de los jefes de departamento de ella; y si responden por una sede, los de los
  responsables de sus facultades.
"""
from django.db.models import Q

from cuentas.permisos import departamentos_visibles
from estructura.models import Jefatura, ResponsableFacultad

from .models import Plan


def planes_visibles(usuario):
    if not (usuario.is_authenticated and usuario.is_active):
        return Plan.objects.none()
    facultades = usuario.facultades_a_cargo.vigentes().values('facultad')
    jefes = Jefatura.objects.vigentes().filter(departamento__facultad__in=facultades)
    sedes = usuario.sedes_a_cargo.vigentes().values('sede')
    decanos = ResponsableFacultad.objects.vigentes().filter(facultad__sede__in=sedes)
    de_otros = (
        Q(departamento__in=departamentos_visibles(usuario))
        | Q(profesor__in=jefes.values('usuario'))
        | Q(profesor__in=decanos.values('usuario'))
    )
    return Plan.objects.filter(
        Q(profesor=usuario) | (de_otros & ~Q(estado=Plan.Estado.BORRADOR))
    )
