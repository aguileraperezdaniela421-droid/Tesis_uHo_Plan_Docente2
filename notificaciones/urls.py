from django.urls import path

from . import views

app_name = 'notificaciones'
urlpatterns = [
    path('', views.ListaView.as_view(), name='lista'),
    path('<int:pk>/', views.AbrirView.as_view(), name='abrir'),
    path('leer-todas/', views.LeerTodasView.as_view(), name='leer_todas'),
]
