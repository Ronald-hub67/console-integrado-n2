from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard_view, name="dashboard"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("api/metrics/", views.api_metrics_view, name="api_metrics"),
    path("servicos/", views.servicos_view, name="servicos"),
    path("servicos/acao/", views.servicos_action_view, name="servicos_action"),
    path("servicos/recuperar-ssh/", views.recuperar_ssh_view, name="recuperar_ssh"),
    path("dns/", views.dns_view, name="dns"),
    path("dhcp/", views.dhcp_view, name="dhcp"),
    path("samba/", views.samba_view, name="samba"),
    path("vdi/", views.vdi_view, name="vdi"),
    path("auditoria/", views.auditoria_view, name="auditoria"),
    path("arquivos/", views.arquivos_view, name="arquivos"),
    path("arquivos/download/<str:nome>/", views.download_view, name="download_arquivo"),
    path("email/", views.email_view, name="email"),
    path("ssh/", views.ssh_view, name="ssh"),
    path("logs/", views.logs_view, name="logs"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
]