from django.urls import path

from . import views

app_name = 'reportes'
urlpatterns = [
    path('', views.TableroView.as_view(), name='tablero'),
    path('planes/', views.BuscarPlanesView.as_view(), name='planes'),
    path('actividades/', views.BuscarActividadesView.as_view(), name='actividades'),
]
