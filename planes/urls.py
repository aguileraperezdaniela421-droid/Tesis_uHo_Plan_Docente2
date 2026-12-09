from django.urls import path

from . import views

app_name = 'planes'

urlpatterns = [
    path('', views.MisPlanesView.as_view(), name='lista'),
    path('nuevo/', views.CrearPlanView.as_view(), name='crear'),
    path('<int:pk>/', views.PlanDetalleView.as_view(), name='detalle'),
    path('<int:pk>/copiar/', views.CopiarView.as_view(), name='copiar'),
    path('<int:pk>/actividades/nueva/', views.ActividadCrearView.as_view(), name='actividad_crear'),
    path('actividades/<int:pk>/editar/', views.ActividadEditarView.as_view(), name='actividad_editar'),
    path('actividades/<int:pk>/borrar/', views.ActividadBorrarView.as_view(), name='actividad_borrar'),
]
