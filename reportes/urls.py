from django.urls import path

from . import views

app_name = 'reportes'
urlpatterns = [
    path('', views.TableroView.as_view(), name='tablero'),
    path('planes/', views.BuscarPlanesView.as_view(), name='planes'),
    path('actividades/', views.BuscarActividadesView.as_view(), name='actividades'),
    path(
        'exportar/consolidado/<str:formato>/', views.InformeConsolidadoView.as_view(),
        name='consolidado',
    ),
    path('exportar/plan/<int:pk>/<str:formato>/', views.InformePlanView.as_view(), name='plan'),
    path('exportar/agenda/<int:pk>/<str:formato>/', views.InformeAgendaView.as_view(), name='agenda'),
    path(
        'exportar/evaluaciones/<int:pk>/<str:formato>/',
        views.InformeEvaluacionesView.as_view(), name='evaluaciones',
    ),
]
