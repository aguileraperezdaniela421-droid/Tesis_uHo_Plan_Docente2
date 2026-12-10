from django.urls import path

from . import views

app_name = 'importaciones'
urlpatterns = [
    path('', views.ListaView.as_view(), name='lista'),
    path('subir/', views.SubirView.as_view(), name='subir'),
    path('plantilla/', views.PlantillaView.as_view(), name='plantilla'),
    path('<int:pk>/', views.PrevisualizarView.as_view(), name='previsualizar'),
    path('<int:pk>/confirmar/', views.ConfirmarView.as_view(), name='confirmar'),
    path('<int:pk>/descartar/', views.DescartarView.as_view(), name='descartar'),
]
