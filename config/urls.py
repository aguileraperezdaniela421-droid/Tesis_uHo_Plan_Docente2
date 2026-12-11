from django.urls import include, path

urlpatterns = [
    path('cuentas/', include('cuentas.urls')),
    path('estructura/', include('estructura.urls')),
    path('auditoria/', include('auditoria.urls')),
    path('catalogos/', include('catalogos.urls')),
    path('planes/', include('planes.urls')),
    path('importaciones/', include('importaciones.urls')),
    path('agenda/', include('agenda.urls')),
    path('seguimiento/', include('seguimiento.urls')),
    path('evaluaciones/', include('evaluaciones.urls')),
    path('avisos/', include('notificaciones.urls')),
    path('consultas/', include('reportes.urls')),
    path('api/', include('api.urls')),
    path('', include('core.urls')),
]
