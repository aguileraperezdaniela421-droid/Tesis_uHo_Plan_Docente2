from django.urls import path

from . import pantallas, views

app_name = 'api'
urlpatterns = [
    path('tokens/', pantallas.TokensView.as_view(), name='tokens'),
    path('tokens/<int:pk>/revocar/', pantallas.RevocarView.as_view(), name='revocar'),
    path('v1/', views.indice, name='indice'),
    path('v1/planes/', views.planes, name='planes'),
    path('v1/planes/<int:pk>/', views.plan, name='plan'),
    path('v1/planes/<int:pk>/avance/', views.avance, name='avance'),
]
