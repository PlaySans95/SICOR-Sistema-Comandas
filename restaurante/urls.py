from django.urls import path
from . import views

urlpatterns = [
    path('', views.iniciar_sesion, name='login'),
    path('registro/', views.registrar_usuario, name='registro'),
    path('logout/', views.cerrar_sesion, name='logout'),
    path('mesero/', views.vista_mesero, name='mesero'),
    path('cocina/', views.vista_cocina, name='cocina'),
    path('caja/', views.vista_caja, name='caja'),
    path('admin_reportes/', views.vista_admin_reportes, name='admin_reportes'),
    path('reportes/', views.vista_reportes, name='reportes'),
]