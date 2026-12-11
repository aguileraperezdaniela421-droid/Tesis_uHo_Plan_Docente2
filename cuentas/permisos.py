"""Única fuente de verdad sobre roles y ámbitos. Las vistas preguntan aquí.

- Superadmin: `is_superuser`.
- Administrador institucional y Directivo: asignaciones de rol vigentes.
- Jefe de departamento: jefaturas vigentes (no se asigna aparte).
- Profesor: perfil docente activo.
"""
from django.db.models import Q
from django.utils import timezone

from estructura.models import Departamento, Jefatura

from .models import AsignacionRol

Rol = AsignacionRol.Rol


def _activo(usuario):
    return usuario.is_authenticated and usuario.is_active


def es_administrador(usuario):
    if not _activo(usuario):
        return False
    return usuario.is_superuser or usuario.asignaciones.vigentes().filter(
        rol=Rol.ADMINISTRADOR
    ).exists()


def es_privilegiado(usuario):
    """Superadmin o administrador (vigente o programado)."""
    return usuario.is_superuser or usuario.asignaciones.filter(
        Q(hasta__isnull=True) | Q(hasta__gte=timezone.localdate()), rol=Rol.ADMINISTRADOR
    ).exists()


def puede_modificar(actor, cuenta):
    """Las cuentas privilegiadas solo las modifica un Superadmin."""
    return actor.is_superuser or (es_administrador(actor) and not es_privilegiado(cuenta))


def puede_cambiar_acceso(actor, cuenta):
    """Segregación de funciones: nadie altera su propio acceso, salvo el Superadmin."""
    return actor.is_superuser or actor.pk != cuenta.pk


def departamentos_visibles(usuario):
    """Departamentos cuyos planes puede consultar, además de su propio plan."""
    if not _activo(usuario):
        return Departamento.objects.none()
    if usuario.is_superuser:
        return Departamento.objects.all()
    dirigidos = Jefatura.objects.vigentes().filter(usuario=usuario)
    ambitos = usuario.asignaciones.vigentes().filter(rol=Rol.DIRECTIVO)
    return Departamento.objects.filter(
        Q(pk__in=dirigidos.values('departamento'))
        | Q(pk__in=ambitos.values('departamento'))
        | Q(facultad__in=ambitos.values('facultad'))
        | Q(facultad__sede__in=ambitos.values('sede'))
    )


def consulta_ambito(usuario):
    """Quien consulta planes de otros: Superadmin, directivos, jefes y responsables."""
    if not _activo(usuario):
        return False
    return (
        usuario.is_superuser
        or usuario.asignaciones.vigentes().filter(rol=Rol.DIRECTIVO).exists()
        or Jefatura.objects.vigentes().filter(usuario=usuario).exists()
        or usuario.facultades_a_cargo.vigentes().exists()
        or usuario.sedes_a_cargo.vigentes().exists()
    )


def roles_de(usuario):
    """Nombres de los roles vigentes de un usuario."""
    if not _activo(usuario):
        return []
    asignados = set(usuario.asignaciones.vigentes().values_list('rol', flat=True))
    perfil = getattr(usuario, 'perfil_docente', None)
    roles = [
        ('Superadmin', usuario.is_superuser),
        (Rol.ADMINISTRADOR.label, Rol.ADMINISTRADOR in asignados),
        (Rol.DIRECTIVO.label, Rol.DIRECTIVO in asignados),
        ('Responsable de sede', usuario.sedes_a_cargo.vigentes().exists()),
        ('Responsable de facultad', usuario.facultades_a_cargo.vigentes().exists()),
        ('Jefe de departamento', Jefatura.objects.vigentes().filter(usuario=usuario).exists()),
        ('Profesor', perfil is not None and perfil.activo),
    ]
    return [nombre for nombre, tiene in roles if tiene]
