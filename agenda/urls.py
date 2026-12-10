from django.urls import path

from . import views

app_name = 'agenda'
urlpatterns = [
    path('', views.AgendaMiaView.as_view(), name='mia'),
    path('plan/<int:pk>/', views.AgendaPlanView.as_view(), name='plan'),
    path('plan/<int:pk>/nueva/', views.TareaCrearView.as_view(), name='crear'),
    path('tareas/<int:pk>/', views.TareaDetalleView.as_view(), name='tarea'),
    path('tareas/<int:pk>/editar/', views.TareaEditarView.as_view(), name='editar'),
    path('tareas/<int:pk>/borrar/', views.TareaBorrarView.as_view(), name='borrar'),
]
