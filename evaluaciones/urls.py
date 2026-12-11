from django.urls import path

from . import views

app_name = 'evaluaciones'
urlpatterns = [
    path('plan/<int:pk>/', views.PanelView.as_view(), name='plan'),
    path(
        'plan/<int:pk>/semestre/<int:numero>/autoevaluacion/',
        views.AutoevaluarView.as_view(), name='autoevaluar',
    ),
    path('plan/<int:pk>/semestre/<int:numero>/evaluar/', views.EvaluarView.as_view(), name='evaluar'),
    path('plan/<int:pk>/cierre/', views.CerrarView.as_view(), name='cerrar'),
]
