"""Envío de avisos: siempre internos y, si está activado, también por correo.

El correo se configura con las variables CORREO_* de `.env` (ver docs/notificaciones.md). Un fallo
del servidor de correo se registra en el log y nunca interrumpe la operación que generó el aviso.
"""
import hashlib
import logging

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction

from .models import Notificacion

log = logging.getLogger('notificaciones')


def notificar(destinatarios, texto, url='', clave=''):
    """Crea un aviso por persona activa (sin repetir la misma `clave`). Devuelve los creados."""
    creados = []
    vistos = set()
    for persona in destinatarios:
        if persona is None or not persona.is_active or persona.pk in vistos:
            continue
        vistos.add(persona.pk)
        if clave and Notificacion.objects.filter(destinatario=persona, clave=clave).exists():
            continue
        aviso = Notificacion.objects.create(
            destinatario=persona, texto=texto[:250], url=url, clave=clave
        )
        creados.append(aviso)
        if settings.CORREO_ACTIVO and persona.email:
            transaction.on_commit(lambda aviso=aviso: _enviar_correo(aviso))
    return creados


CORREO_CAIDO = 'notificaciones:correo-caido'
PAUSA_TRAS_FALLO = 5 * 60  # segundos


def _enviar_correo(aviso):
    # Si el servidor de correo acaba de fallar, no se reintenta durante un rato: cada intento
    # haría esperar hasta EMAIL_TIMEOUT a quien aprueba o evalúa. El aviso interno ya existe.
    if cache.get(CORREO_CAIDO):
        return
    enlace = f'{settings.SITIO_URL.rstrip("/")}{aviso.url}' if aviso.url else settings.SITIO_URL
    cuerpo = (
        f'{aviso.texto}\n\nConsúltelo en UHo PlanDocente: {enlace}\n\n'
        'Este es un aviso automático; no responda a este correo.'
    )
    try:
        send_mail(
            f'[PlanDocente] {aviso.texto}'[:150], cuerpo, None, [aviso.destinatario.email]
        )
    except Exception:  # El correo es una copia: su fallo no debe afectar al sistema.
        log.exception('No se pudo enviar el correo del aviso %s', aviso.pk)
        cache.set(CORREO_CAIDO, True, PAUSA_TRAS_FALLO)


def avisos_diarios(hoy=None):
    """Plazos de evaluación que vencen y actividades atrasadas. Devuelve cuántos avisos creó.

    Se ejecuta una vez al día con `python manage.py enviar_avisos`. Las claves impiden repetir un
    aviso, así que ejecutarlo varias veces no duplica nada.
    """
    from datetime import timedelta

    from django.urls import reverse
    from django.utils import timezone

    from catalogos.models import Configuracion, Semestre
    from planes import flujo
    from planes.models import Plan
    from seguimiento.servicios import (
        actividades_aprobadas, atrasada, porcentaje, ultimos_avances,
    )

    hoy = hoy or timezone.localdate()
    dias = Configuracion.actual().dias_aviso
    # Planes aprobados, sin cierre y de cursos que no han terminado.
    abiertos = Plan.objects.filter(
        versiones__isnull=False, cierre__isnull=True, curso__fin__gte=hoy
    ).distinct()
    creados = 0

    semestres = Semestre.objects.filter(
        evaluacion_apertura__lte=hoy, evaluacion_cierre__gte=hoy,
        evaluacion_cierre__lte=hoy + timedelta(days=dias),
    )
    for semestre in semestres:
        nombre = semestre.get_numero_display().lower()
        vence = f'{semestre.evaluacion_cierre:%d/%m/%Y}'
        planes = abiertos.filter(curso=semestre.curso_id).exclude(
            evaluaciones__semestre=semestre
        ).select_related('profesor', 'curso', 'departamento')
        for plan in planes:
            url = reverse('evaluaciones:plan', args=[plan.pk])
            if not plan.autoevaluaciones.filter(semestre=semestre).exists():
                creados += len(notificar(
                    [plan.profesor],
                    f'El plazo de autoevaluación del {nombre} vence el {vence}.',
                    url, clave=f'autoevaluacion-{plan.pk}-{semestre.pk}',
                ))
            creados += len(notificar(
                [flujo.aprobador(plan)],
                f'Vence el {vence} el plazo para evaluar el {nombre} de '
                f'{plan.profesor.nombre_visible}.',
                url, clave=f'evaluar-{plan.pk}-{semestre.pk}',
            ))

    planes = list(abiertos.select_related('profesor', 'curso', 'departamento'))
    # Sobre la versión aprobada vigente; las borradas en una modificación en curso no se avisan.
    aprobadas = actividades_aprobadas(planes)
    vencidas = [
        a for lista in aprobadas.values() for a in lista if a.existe and a.fecha_limite < hoy
    ]
    vigentes = ultimos_avances(vencidas)
    for plan in planes:
        atrasos = [
            a for a in vencidas
            if a.plan_id == plan.pk and atrasada(a, porcentaje(a, vigentes.get(a.pk)), hoy)
        ]
        for actividad in atrasos:
            creados += len(notificar(
                [plan.profesor],
                f'La actividad «{actividad.descripcion}» venció el '
                f'{actividad.fecha_limite:%d/%m/%Y} sin cumplirse.',
                reverse('seguimiento:actividad', args=[actividad.pk]),
                # Con la fecha: si se aplaza y vuelve a vencer, se avisa de nuevo.
                clave=f'atraso-{actividad.pk}-{actividad.fecha_limite:%Y%m%d}',
            ))
        if atrasos:
            cantidad = len(atrasos)
            plural = 'actividad atrasada' if cantidad == 1 else 'actividades atrasadas'
            creados += len(notificar(
                [flujo.aprobador(plan)],
                f'El plan {plan.curso} de {plan.profesor.nombre_visible} tiene {cantidad} {plural}.',
                reverse('seguimiento:plan', args=[plan.pk]),
                # Según qué actividades están atrasadas, no solo cuántas: otro conjunto, otro aviso.
                clave=f'atrasos-{plan.pk}-' + hashlib.sha256(
                    ','.join(str(a.pk) for a in sorted(atrasos, key=lambda a: a.pk)).encode()
                ).hexdigest()[:16],
            ))
    return creados
