from django.urls import include, path

urlpatterns = [
    path('cuentas/', include('cuentas.urls')),
    path('estructura/', include('estructura.urls')),
    path('auditoria/', include('auditoria.urls')),
    path('catalogos/', include('catalogos.urls')),
    path('planes/', include('planes.urls')),
    path('', include('core.urls')),
]
