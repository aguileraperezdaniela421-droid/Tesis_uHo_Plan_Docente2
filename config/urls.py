from django.urls import include, path

urlpatterns = [
    path('cuentas/', include('cuentas.urls')),
    path('estructura/', include('estructura.urls')),
    path('auditoria/', include('auditoria.urls')),
    path('', include('core.urls')),
]
