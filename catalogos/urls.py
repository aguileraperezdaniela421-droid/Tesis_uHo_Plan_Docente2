from django.urls import path

from . import views

app_name = 'catalogos'

urlpatterns = [path('configuracion/', views.ConfiguracionView.as_view(), name='configuracion')]

for ruta, prefijo in (
    ('cursos', 'Curso'),
    ('semestres', 'Semestre'),
    ('dimensiones', 'Dimension'),
    ('tipos', 'Tipo'),
    ('indicadores', 'Indicador'),
    ('plantillas', 'Plantilla'),
    ('actividades', 'Actividad'),
    ('resultados', 'Resultado'),
):
    urlpatterns += [
        path(f'{ruta}/', getattr(views, f'{prefijo}Lista').as_view(), name=ruta),
        path(f'{ruta}/nuevo/', getattr(views, f'{prefijo}Crear').as_view(), name=f'{ruta}_crear'),
        path(
            f'{ruta}/<int:pk>/editar/',
            getattr(views, f'{prefijo}Editar').as_view(),
            name=f'{ruta}_editar',
        ),
    ]
    borrar = getattr(views, f'{prefijo}Borrar', None)  # Las dimensiones no se borran.
    if borrar:
        urlpatterns.append(
            path(f'{ruta}/<int:pk>/borrar/', borrar.as_view(), name=f'{ruta}_borrar')
        )
