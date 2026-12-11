"""Quién escribe y quién consulta la agenda de un plan."""
from planes.permisos import planes_visibles


def agenda_abierta(plan):
    """La agenda se abre cuando el plan tiene una versión aprobada (sigue vigente en una modificación)."""
    return plan.versiones.exists()


def cerrada(plan):
    """Tras el cierre anual la agenda y el seguimiento quedan en solo lectura."""
    from evaluaciones.models import CierreAnual

    return CierreAnual.objects.filter(plan=plan).exists()


def puede_escribir(usuario, plan):
    return plan.profesor_id == usuario.pk and agenda_abierta(plan) and not cerrada(plan)


def puede_consultar(usuario, plan):
    return planes_visibles(usuario).filter(pk=plan.pk).exists()
