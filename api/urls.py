from django.urls import path

from . import views

app_name = 'api'
urlpatterns = [
    path('v1/', views.indice, name='indice'),
    path('v1/planes/', views.planes, name='planes'),
    path('v1/planes/<int:pk>/', views.plan, name='plan'),
    path('v1/planes/<int:pk>/avance/', views.avance, name='avance'),
]
