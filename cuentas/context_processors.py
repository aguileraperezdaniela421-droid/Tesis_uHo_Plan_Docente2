from . import permisos


def roles(request):
    perfil = getattr(request.user, 'perfil_docente', None)
    es_profesor = perfil is not None and perfil.activo
    return {
        'es_administrador': permisos.es_administrador(request.user),
        'es_profesor': es_profesor,
        'tiene_planes': request.user.is_authenticated
        and (es_profesor or request.user.planes.exists()),
    }
