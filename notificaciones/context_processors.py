def avisos(request):
    if not request.user.is_authenticated:
        return {}
    return {'avisos_sin_leer': request.user.notificaciones.filter(leida=False).count()}
