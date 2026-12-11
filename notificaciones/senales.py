"""Avisos de cada paso del circuito y de las evaluaciones, sin tocar esos módulos."""
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.urls import reverse

from evaluaciones.models import CierreAnual, EvaluacionParcial
from planes import flujo
from planes.models import Decision

from .servicios import notificar

Tipo = Decision.Tipo
# Pasos que esperan una decisión del aprobador.
AL_APROBADOR = {
    Tipo.ENVIO: '{autor} envió su plan {curso} a revisión.',
    Tipo.SOLICITUD: '{autor} solicita modificar su plan {curso} aprobado.',
}
# Decisiones que recibe el autor del plan.
AL_AUTOR = {
    Tipo.APROBACION: 'Su plan {curso} fue aprobado.',
    Tipo.DEVOLUCION: 'Su plan {curso} fue devuelto con observaciones.',
    Tipo.AUTORIZACION: 'Se autorizó la modificación de su plan {curso}.',
    Tipo.RECHAZO: 'No se autorizó la modificación de su plan {curso}.',
}


@receiver(post_save, sender=Decision)
def avisar_decision(sender, instance, created, **kwargs):
    if not created:
        return
    plan = instance.plan
    datos = {'autor': plan.profesor.nombre_visible, 'curso': plan.curso}
    url = reverse('planes:detalle', args=[plan.pk])
    if instance.tipo in AL_APROBADOR:
        notificar([flujo.aprobador(plan)], AL_APROBADOR[instance.tipo].format(**datos), url)
    elif instance.tipo in AL_AUTOR:
        notificar([plan.profesor], AL_AUTOR[instance.tipo].format(**datos), url)


@receiver(post_save, sender=EvaluacionParcial)
def avisar_evaluacion(sender, instance, created, **kwargs):
    if created:
        notificar(
            [instance.plan.profesor],
            f'Se registró la evaluación del {instance.semestre.get_numero_display().lower()} '
            f'de su plan {instance.plan.curso}: {instance.resultado}.',
            reverse('evaluaciones:plan', args=[instance.plan_id]),
        )


@receiver(post_save, sender=CierreAnual)
def avisar_cierre(sender, instance, created, **kwargs):
    if created:
        notificar(
            [instance.plan.profesor],
            f'Se registró el cierre anual de su plan {instance.plan.curso}: {instance.resultado}.',
            reverse('evaluaciones:plan', args=[instance.plan_id]),
        )
