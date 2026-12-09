from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = 'cuentas'

urlpatterns = [
    path('entrar/', views.EntrarView.as_view(), name='entrar'),
    path('salir/', LogoutView.as_view(), name='salir'),
    path('contrasena/', views.CambiarClaveView.as_view(), name='cambiar_clave'),
    path('confirmar/', views.ConfirmarClaveView.as_view(), name='confirmar'),
    path('usuarios/', views.UsuarioListaView.as_view(), name='usuarios'),
    path('usuarios/nuevo/', views.CrearCuentaView.as_view(), name='crear'),
    path('usuarios/<int:pk>/', views.UsuarioDetalleView.as_view(), name='usuario'),
    path('usuarios/<int:pk>/editar/', views.UsuarioEditarView.as_view(), name='usuario_editar'),
    path('usuarios/<int:pk>/contrasena/', views.RestablecerClaveView.as_view(), name='usuario_clave'),
    path('usuarios/<int:pk>/perfil/', views.PerfilDocenteView.as_view(), name='perfil'),
    path('usuarios/<int:pk>/rol/', views.AsignarRolView.as_view(), name='rol_asignar'),
    path('usuarios/<int:pk>/superadmin/', views.SuperadminView.as_view(), name='superadmin'),
    path('roles/<int:pk>/retirar/', views.RetirarRolView.as_view(), name='rol_retirar'),
]
