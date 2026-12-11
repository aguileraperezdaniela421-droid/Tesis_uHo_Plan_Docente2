from . import permisos


def roles(request):
    perfil = getattr(request.user, 'perfil_docente', None)
    es_profesor = perfil is not None and perfil.activo
    revisa = request.user.is_authenticated and (
        request.user.jefaturas.vigentes().exists()
        or request.user.facultades_a_cargo.vigentes().exists()
        or request.user.sedes_a_cargo.vigentes().exists()
    )
    return {
        'revisa_planes': revisa,
        'es_administrador': permisos.es_administrador(request.user),
        'consulta_ambito': permisos.consulta_ambito(request.user),
        'es_profesor': es_profesor,
        'tiene_planes': request.user.is_authenticated
        and (es_profesor or request.user.planes.exists()),
    }
