from django.urls import path

from . import views

app_name = 'seguimiento'
urlpatterns = [
    path('actividades/<int:pk>/', views.AvanceActividadView.as_view(), name='actividad'),
    path('plan/<int:pk>/', views.SeguimientoPlanView.as_view(), name='plan'),
]
