from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('api/metrics/', views.api_metrics_view, name='api_metrics'),
    path('servicos/', views.servicos_view, name='servicos'),
    path('arquivos/', views.arquivos_view, name='arquivos'),
    path('arquivos/download/<str:nome>/', views.download_view, name='download'),
    path('email/', views.email_view, name='email'),
    path('ssh/', views.ssh_view, name='ssh'),
    path('logs/', views.logs_view, name='logs'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
]
