from django.contrib import admin
from django.urls import path
from dashboard.views import login_view, logout_view, dashboard_view, api_metrics_view, arquivos_view, download_view, servicos_view, email_view, ssh_view, logs_view

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', login_view, name='login'),
    path('logout/', logout_view, name='logout'),
    path('dashboard/', dashboard_view, name='dashboard'),
    path('api/metrics/', api_metrics_view, name='api_metrics'),
    path('arquivos/', arquivos_view, name='arquivos'),
    path('arquivos/download/<str:nome>/', download_view, name='download_arquivo'),
    path('servicos/', servicos_view, name='servicos'),
    path('email/', email_view, name='email'),
    path('ssh/', ssh_view, name='ssh'),
    path('logs/', logs_view, name='logs'),
]
