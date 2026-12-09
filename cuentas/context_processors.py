from . import permisos


def roles(request):
    return {'es_administrador': permisos.es_administrador(request.user)}
