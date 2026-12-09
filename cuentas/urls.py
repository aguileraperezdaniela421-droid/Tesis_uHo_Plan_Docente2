from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = 'cuentas'

urlpatterns = [
    path('entrar/', views.EntrarView.as_view(), name='entrar'),
    path('salir/', LogoutView.as_view(), name='salir'),
    path('contrasena/', views.CambiarClaveView.as_view(), name='cambiar_clave'),
    path('crear/', views.CrearCuentaView.as_view(), name='crear'),
]
