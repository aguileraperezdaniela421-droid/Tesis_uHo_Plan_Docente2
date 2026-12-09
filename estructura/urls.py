from django.urls import path

from . import views

app_name = 'estructura'

urlpatterns = []
for ruta, prefijo in (
    ('sedes', 'Sede'),
    ('facultades', 'Facultad'),
    ('departamentos', 'Departamento'),
    ('jefaturas', 'Jefatura'),
    ('responsables', 'Responsable'),
    ('responsables_sede', 'SedeResponsable'),
):
    lista, crear, editar, borrar = (
        getattr(views, f'{prefijo}{accion}').as_view()
        for accion in ('Lista', 'Crear', 'Editar', 'Borrar')
    )
    urlpatterns += [
        path(f'{ruta}/', lista, name=ruta),
        path(f'{ruta}/nuevo/', crear, name=f'{ruta}_crear'),
        path(f'{ruta}/<int:pk>/editar/', editar, name=f'{ruta}_editar'),
        path(f'{ruta}/<int:pk>/borrar/', borrar, name=f'{ruta}_borrar'),
    ]
