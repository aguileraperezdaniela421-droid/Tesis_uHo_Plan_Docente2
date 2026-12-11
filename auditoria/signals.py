"""Registra altas, cambios, borrados y accesos.

Las operaciones masivas (`QuerySet.update`, `bulk_create`) no emiten señales: no deben usarse
sobre modelos auditados.
"""
from django.apps import apps
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .contexto import peticion_actual
from .models import RegistroAuditoria

Accion = RegistroAuditoria.Accion
# `huella` identifica un token de API: no debe copiarse al registro.
# `filas` son las filas leídas de un XLSX (hasta 2000): ya constan en el archivo y su hash.
IGNORADOS = {'id', 'last_login', 'date_joined', 'huella', 'filas'}


def registrar(accion, request=None, usuario=None, nombre_usuario='', **datos):
    request = request or peticion_actual()
    if usuario is None and request is not None:
        actual = getattr(request, 'user', None)
        usuario = actual if actual is not None and actual.is_authenticated else None
    if not nombre_usuario:
        nombre_usuario = usuario.get_username() if usuario else ('' if request else 'sistema')
    RegistroAuditoria.objects.create(
        accion=accion,
        usuario=usuario,
        nombre_usuario=nombre_usuario[:150],
        ip=(request.META.get('REMOTE_ADDR') or None) if request else None,
        **datos,
    )


def _valores(instancia):
    """Campos legibles de un objeto: {nombre visible: texto}."""
    valores = {}
    for campo in instancia._meta.concrete_fields:
        if campo.name in IGNORADOS:
            continue
        if campo.name == 'password':
            valores['contraseña'] = instancia.password
            continue
        if campo.is_relation:
            valor = getattr(instancia, campo.name)
        elif campo.choices:
            valor = getattr(instancia, f'get_{campo.name}_display')()
        else:
            valor = campo.value_from_object(instancia)
        if isinstance(valor, bool):
            valor = 'Sí' if valor else 'No'
        valores[str(campo.verbose_name)] = None if valor in (None, '') else str(valor)
    return valores


def _datos(instancia):
    return {
        'modelo': instancia._meta.label_lower,
        'objeto_id': str(instancia.pk),
        'objeto': str(instancia)[:200],
    }


def antes_de_guardar(sender, instance, raw=False, **kwargs):
    anterior = None
    if not raw and not instance._state.adding:
        anterior = sender._default_manager.filter(pk=instance.pk).first()
    instance._auditoria_antes = _valores(anterior) if anterior else None


def despues_de_guardar(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    antes = getattr(instance, '_auditoria_antes', None) or {}
    ahora = _valores(instance)
    cambios = {}
    for nombre, valor in ahora.items():
        if antes.get(nombre) == valor:
            continue
        if nombre == 'contraseña':
            cambios[nombre] = 'establecida' if created else 'cambiada'
        else:
            cambios[nombre] = [antes.get(nombre), valor]
    if created or cambios:
        registrar(
            Accion.CREAR if created else Accion.MODIFICAR, cambios=cambios, **_datos(instance)
        )


def despues_de_borrar(sender, instance, **kwargs):
    cambios = {
        nombre: [valor, None]
        for nombre, valor in _valores(instance).items()
        if nombre != 'contraseña' and valor is not None
    }
    registrar(Accion.BORRAR, cambios=cambios, **_datos(instance))


def auditar(*etiquetas):
    for etiqueta in etiquetas:
        modelo = apps.get_model(etiqueta)
        pre_save.connect(antes_de_guardar, sender=modelo)
        post_save.connect(despues_de_guardar, sender=modelo)
        post_delete.connect(despues_de_borrar, sender=modelo)


@receiver(user_logged_in)
def entrada(sender, request, user, **kwargs):
    registrar(Accion.ENTRADA, request=request, usuario=user)


@receiver(user_logged_out)
def salida(sender, request, user, **kwargs):
    if user is not None:
        registrar(Accion.SALIDA, request=request, usuario=user)


@receiver(user_login_failed)
def entrada_fallida(sender, credentials, request=None, **kwargs):
    registrar(
        Accion.ENTRADA_FALLIDA,
        request=request,
        nombre_usuario=str(credentials.get('username') or 'desconocido'),
    )
