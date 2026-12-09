from django.urls import path

from . import views

app_name = 'planes'

urlpatterns = [
    path('', views.MisPlanesView.as_view(), name='lista'),
    path('nuevo/', views.CrearPlanView.as_view(), name='crear'),
    path('<int:pk>/', views.PlanDetalleView.as_view(), name='detalle'),
    path('revision/', views.BandejaView.as_view(), name='bandeja'),
    path('versiones/<int:pk>/', views.VersionView.as_view(), name='version'),
    path('<int:pk>/enviar/', views.EnviarView.as_view(), name='enviar'),
    path('<int:pk>/decidir/', views.DecidirView.as_view(), name='decidir'),
    path('<int:pk>/modificacion/', views.SolicitarModificacionView.as_view(), name='solicitar'),
    path(
        '<int:pk>/modificacion/decidir/',
        views.DecidirModificacionView.as_view(),
        name='decidir_modificacion',
    ),
    path('<int:pk>/copiar/', views.CopiarView.as_view(), name='copiar'),
    path('<int:pk>/actividades/nueva/', views.ActividadCrearView.as_view(), name='actividad_crear'),
    path('actividades/<int:pk>/editar/', views.ActividadEditarView.as_view(), name='actividad_editar'),
    path('actividades/<int:pk>/borrar/', views.ActividadBorrarView.as_view(), name='actividad_borrar'),
]
