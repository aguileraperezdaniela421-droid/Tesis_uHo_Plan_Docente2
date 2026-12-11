"""Envío de avisos: siempre internos y, si está activado, también por correo.

El correo se configura con las variables CORREO_* de `.env` (ver docs/notificaciones.md). Un fallo
del servidor de correo se registra en el log y nunca interrumpe la operación que generó el aviso.
"""
import logging

from django.conf import settings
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


def _enviar_correo(aviso):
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
