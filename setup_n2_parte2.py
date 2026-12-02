import os
from pathlib import Path

BASE = Path("backend")

def write_file(rel_path: str, content: str):
    target = BASE / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content.strip() + "\n", encoding="utf-8")
    print(f"[OK] {target}")

# 1. core/settings.py
write_file("core/settings.py", '''
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Carrega variaveis de backend/.env se existir
env_file = BASE_DIR / ".env"
if env_file.exists():
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "django-insecure-%4z-_m+7@ngr46j69=)l4b4-vkkw=ckix6e+01gwq%g6yg4zgx")
DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() == "true"

ALLOWED_HOSTS = [
    "192.168.100.10",
    "192.168.56.10",
    "localhost",
    "127.0.0.1",
    "site.empresa.test",
    "console.empresa.test",
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "core.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "core.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Fortaleza"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

# Configuracao do Agente VDI (Rede Host-Only)
VDI_AGENT_URL = os.getenv("VDI_AGENT_URL", "http://192.168.56.1:8765")
VDI_AGENT_TOKEN = os.getenv("VDI_AGENT_TOKEN", "")
''')

# 2. dashboard/models.py
write_file("dashboard/models.py", '''
from django.db import models


class AuditLog(models.Model):
    timestamp = models.DateTimeField(auto_now_add=True)
    username = models.CharField(max_length=150)
    role = models.CharField(max_length=50, default="Desconhecido")
    source_ip = models.CharField(max_length=64, default="127.0.0.1")
    module = models.CharField(max_length=40)
    action = models.CharField(max_length=80)
    target = models.CharField(max_length=160, blank=True, default="")
    status = models.CharField(max_length=20, default="SUCESSO")
    details = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"[{self.timestamp:%Y-%m-%d %H:%M:%S}] {self.username} - {self.module}:{self.action} ({self.status})"


class DnsRecord(models.Model):
    RECORD_TYPES = [
        ("A", "A (IPv4)"),
        ("CNAME", "CNAME (Alias)"),
    ]
    hostname = models.CharField(max_length=63, unique=True)
    record_type = models.CharField(max_length=10, choices=RECORD_TYPES, default="A")
    target_value = models.CharField(max_length=120)
    create_ptr = models.BooleanField(default=True)
    created_by = models.CharField(max_length=150, default="sistema")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["hostname"]

    def __str__(self):
        return f"{self.hostname}.empresa.test ({self.record_type} -> {self.target_value})"


class DhcpReservation(models.Model):
    hostname = models.CharField(max_length=63)
    mac_address = models.CharField(max_length=17, unique=True)
    ip_address = models.GenericIPAddressField(protocol="IPv4", unique=True)
    description = models.CharField(max_length=160, blank=True, default="")
    created_by = models.CharField(max_length=150, default="sistema")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ip_address"]

    def __str__(self):
        return f"{self.hostname} ({self.mac_address} -> {self.ip_address})"


class SambaShare(models.Model):
    name = models.CharField(max_length=64, unique=True)
    path = models.CharField(max_length=255)
    comment = models.CharField(max_length=160, default="Compartilhamento Corporativo")
    valid_users = models.CharField(max_length=200, default="ronald")
    read_only = models.BooleanField(default=False)
    browseable = models.BooleanField(default=True)
    created_by = models.CharField(max_length=150, default="sistema")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"\\\\192.168.100.10\\{self.name}"


class VdiInstance(models.Model):
    instance_name = models.CharField(max_length=64, unique=True)
    owner = models.CharField(max_length=64)
    profile = models.CharField(max_length=32, default="perfil-leve")
    rdp_port = models.IntegerField(unique=True)
    status = models.CharField(max_length=32, default="PROVISIONED")
    uuid = models.CharField(max_length=64, blank=True, default="")
    created_by = models.CharField(max_length=150, default="sistema")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.instance_name} ({self.owner} - RDP:{self.rdp_port})"
''')

# 3. dashboard/admin.py
write_file("dashboard/admin.py", '''
from django.contrib import admin
from .models import AuditLog, DnsRecord, DhcpReservation, SambaShare, VdiInstance

admin.site.register(AuditLog)
admin.site.register(DnsRecord)
admin.site.register(DhcpReservation)
admin.site.register(SambaShare)
admin.site.register(VdiInstance)
''')

# 4. dashboard/services.py
write_file("dashboard/services.py", '''
import ipaddress
import json
import os
import re
import subprocess
import time
import urllib.request
from datetime import datetime

import psutil
import requests
from django.conf import settings

from .models import AuditLog, DnsRecord, DhcpReservation, SambaShare, VdiInstance


def get_client_ip(request):
    if not request:
        return "127.0.0.1"
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "127.0.0.1")


def get_role_label(user):
    if not user or not user.is_authenticated:
        return "Anonimo"
    groups = list(user.groups.values_list("name", flat=True))
    if "Administrador" in groups or user.is_superuser or user.username == "admin_n2":
        return "Administrador"
    if "Operador" in groups or user.username == "operador_n2":
        return "Operador"
    return "Leitor"


def log_audit(request, module: str, action: str, target: str = "", status: str = "SUCESSO", details: str = "", username_override: str = ""):
    user = getattr(request, "user", None) if request else None
    uname = username_override or (user.username if (user and user.is_authenticated) else "anonimo")
    role = get_role_label(user) if not username_override else "Autenticacao"
    ip = get_client_ip(request)
    AuditLog.objects.create(
        username=uname,
        role=role,
        source_ip=ip,
        module=module,
        action=action,
        target=target[:160],
        status=status,
        details=details[:2000],
    )


def get_system_metrics():
    cpu = psutil.cpu_percent(interval=0.1)
    mem = psutil.virtual_memory()
    disk_path = "/srv/portal/arquivos" if os.path.exists("/srv/portal/arquivos") else "/"
    disk = psutil.disk_usage(disk_path)
    boot = psutil.boot_time()
    uptime_h = round((time.time() - boot) / 3600, 1)
    return {
        "cpu": cpu,
        "ram_used": round(mem.used / (1024**3), 1),
        "ram_total": round(mem.total / (1024**3), 1),
        "ram_percent": mem.percent,
        "disk_used": round(disk.used / (1024**3), 1),
        "disk_total": round(disk.total / (1024**3), 1),
        "disk_percent": disk.percent,
        "uptime_h": uptime_h,
    }


MANAGED_SERVICES = [
    {"id": "apache2", "name": "Apache (HTTP)", "port": "80 / 8000", "service_name": "apache2", "category": "Parte 1"},
    {"id": "vsftpd", "name": "vsftpd (FTP)", "port": "21", "service_name": "vsftpd", "category": "Parte 1"},
    {"id": "postfix", "name": "Postfix (SMTP)", "port": "25", "service_name": "postfix", "category": "Parte 1"},
    {"id": "dovecot", "name": "Dovecot (IMAP)", "port": "143", "service_name": "dovecot", "category": "Parte 1"},
    {"id": "ssh", "name": "OpenSSH (SSH)", "port": "22", "service_name": "ssh", "category": "Parte 1"},
    {"id": "bind9", "name": "BIND 9 (DNS Interno)", "port": "53", "service_name": "bind9", "category": "Parte 2"},
    {"id": "kea-dhcp4-server", "name": "Kea DHCPv4 (Rede Interna)", "port": "67/UDP", "service_name": "kea-dhcp4-server", "category": "Parte 2"},
    {"id": "smbd", "name": "Samba / SMB (Arquivos)", "port": "445", "service_name": "smbd", "category": "Exclusivo (Opcao 9)"},
]


def check_service_status(name):
    try:
        res = subprocess.run(["sudo", "/usr/bin/systemctl", "is-active", name], capture_output=True, text=True, timeout=3)
        st = res.stdout.strip()
        if st == "active":
            return "Ativo"
        if st == "inactive":
            return "Inativo"
        return "Falha"
    except Exception:
        return "Desconhecido"


def get_all_services_status():
    result = []
    for svc in MANAGED_SERVICES:
        item = dict(svc)
        item["status"] = check_service_status(svc["service_name"])
        result.append(item)
    return result


def control_system_service(service_id: str, action: str):
    allowed_ids = {s["id"]: s["service_name"] for s in MANAGED_SERVICES}
    if service_id not in allowed_ids:
        return False, "Servico nao autorizado na lista de gerenciamento."
    if action not in {"start", "stop", "restart", "reload"}:
        return False, "Acao invalida."

    unit = allowed_ids[service_id]
    try:
        res = subprocess.run(
            ["sudo", "/usr/bin/systemctl", action, unit],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if res.returncode != 0:
            return False, (res.stderr or res.stdout or "Erro ao executar systemctl").strip()
        return True, f"Acao '{action}' executada com sucesso em {unit}."
    except Exception as exc:
        return False, str(exc)


def trigger_ssh_recovery():
    try:
        with open("/tmp/console_n2_recover_ssh", "w", encoding="utf-8") as f:
            f.write(f"recover requested at {datetime.now().isoformat()}\\n")
        time.sleep(1.2)
        status = check_service_status("ssh")
        if status == "Ativo":
            return True, "Gatilho systemd acionado: OpenSSH restaurado e ativo."
        return False, f"Gatilho acionado, estado atual do OpenSSH: {status}."
    except Exception as exc:
        return False, str(exc)


def test_http_latency():
    start = time.time()
    try:
        req = urllib.request.Request("http://127.0.0.1/", headers={"User-Agent": "N2-Monitor"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            return {"status_code": resp.status, "time_ms": int((time.time() - start) * 1000), "ok": True}
    except Exception:
        return {"status_code": 0, "time_ms": int((time.time() - start) * 1000), "ok": False}


# ==================== DNS (BIND 9) ====================

DEFAULT_DNS_RECORDS = [
    ("ns1", "A", "192.168.100.10", False),
    ("console", "A", "192.168.100.10", True),
    ("site", "A", "192.168.100.10", False),
    ("www", "A", "192.168.100.10", False),
    ("mail", "A", "192.168.100.10", False),
    ("correio", "A", "192.168.100.10", False),
]


def ensure_default_dns_records():
    if DnsRecord.objects.count() == 0:
        for host, rtype, target, ptr in DEFAULT_DNS_RECORDS:
            DnsRecord.objects.get_or_create(
                hostname=host,
                defaults={
                    "record_type": rtype,
                    "target_value": target,
                    "create_ptr": ptr,
                    "created_by": "sistema",
                },
            )


def _write_root_file(path: str, content: str):
    subprocess.run(
        ["sudo", "/usr/bin/tee", path],
        input=content,
        text=True,
        check=True,
        stdout=subprocess.DEVNULL,
    )


def apply_bind9_configuration():
    ensure_default_dns_records()
    records = list(DnsRecord.objects.all().order_by("hostname"))
    serial = datetime.now().strftime("%Y%m%d%H")

    forward_lines = [
        "$TTL    3600",
        "@       IN      SOA     ns1.empresa.test. admin.empresa.test. (",
        f"                        {serial}      ; Serial",
        "                        3600            ; Refresh",
        "                        900             ; Retry",
        "                        604800          ; Expire",
        "                        300 )           ; Negative Cache TTL",
        "",
        "@       IN      NS      ns1.empresa.test.",
        "@       IN      MX 10   mail.empresa.test.",
        "",
    ]

    ptr_map = {}
    for rec in records:
        if rec.record_type == "CNAME":
            target = rec.target_value if rec.target_value.endswith(".") else f"{rec.target_value}."
            forward_lines.append(f"{rec.hostname:<15} IN      CNAME   {target}")
        else:
            forward_lines.append(f"{rec.hostname:<15} IN      A       {rec.target_value}")
            if rec.create_ptr and rec.target_value.startswith("192.168.100."):
                last_octet = rec.target_value.split(".")[-1]
                ptr_map[last_octet] = f"{rec.hostname}.empresa.test."

    if "10" not in ptr_map:
        ptr_map["10"] = "console.empresa.test."

    reverse_lines = [
        "$TTL    3600",
        "@       IN      SOA     ns1.empresa.test. admin.empresa.test. (",
        f"                        {serial}      ; Serial",
        "                        3600            ; Refresh",
        "                        900             ; Retry",
        "                        604800          ; Expire",
        "                        300 )           ; Negative Cache TTL",
        "",
        "@       IN      NS      ns1.empresa.test.",
    ]
    for octet in sorted(ptr_map.keys(), key=lambda x: int(x)):
        reverse_lines.append(f"{octet:<7} IN      PTR     {ptr_map[octet]}")

    fwd_path = "/etc/bind/zones/db.empresa.test"
    rev_path = "/etc/bind/zones/db.192.168.100"

    old_fwd = open(fwd_path, "r", encoding="utf-8").read() if os.path.exists(fwd_path) else ""
    old_rev = open(rev_path, "r", encoding="utf-8").read() if os.path.exists(rev_path) else ""

    try:
        _write_root_file(fwd_path, "\\n".join(forward_lines) + "\\n")
        _write_root_file(rev_path, "\\n".join(reverse_lines) + "\\n")

        chk_conf = subprocess.run(["sudo", "/usr/bin/named-checkconf"], capture_output=True, text=True, timeout=5)
        if chk_conf.returncode != 0:
            raise RuntimeError(f"named-checkconf falhou: {chk_conf.stderr or chk_conf.stdout}")

        chk_fwd = subprocess.run(
            ["sudo", "/usr/bin/named-checkzone", "empresa.test", fwd_path],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if chk_fwd.returncode != 0:
            raise RuntimeError(f"named-checkzone direta falhou: {chk_fwd.stderr or chk_fwd.stdout}")

        chk_rev = subprocess.run(
            ["sudo", "/usr/bin/named-checkzone", "100.168.192.in-addr.arpa", rev_path],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if chk_rev.returncode != 0:
            raise RuntimeError(f"named-checkzone reversa falhou: {chk_rev.stderr or chk_rev.stdout}")

        rel = subprocess.run(["sudo", "/usr/sbin/rndc", "reload"], capture_output=True, text=True, timeout=5)
        if rel.returncode != 0:
            subprocess.run(["sudo", "/usr/bin/systemctl", "reload", "bind9"], check=True, timeout=8)

        return True, f"Zonas DNS validadas e recarregadas (Serial {serial})."
    except Exception as exc:
        if old_fwd:
            _write_root_file(fwd_path, old_fwd)
        if old_rev:
            _write_root_file(rev_path, old_rev)
        return False, str(exc)


def test_dns_query(fqdn: str):
    clean = re.sub(r"[^a-zA-Z0-9.-]", "", fqdn.strip())
    if not clean:
        return "Informe um FQDN valido."
    try:
        res = subprocess.run(["dig", "@127.0.0.1", clean, "+short"], capture_output=True, text=True, timeout=4)
        out = res.stdout.strip()
        return out if out else "Sem resposta (NXDOMAIN ou registro inexistente)."
    except Exception as exc:
        return f"Erro ao consultar dig: {exc}"


# ==================== DHCP (KEA DHCPv4) ====================

def get_kea_leases():
    lease_file = "/var/lib/kea/kea-leases4.csv"
    leases = []
    if not os.path.exists(lease_file):
        return leases
    try:
        with open(lease_file, "r", encoding="utf-8", errors="ignore") as f:
            lines = [l.strip() for l in f if l.strip()]
        if len(lines) <= 1:
            return leases
        headers = lines[0].split(",")
        for line in lines[1:]:
            cols = line.split(",")
            row = dict(zip(headers, cols))
            expire_ts = int(row.get("expire", "0") or 0)
            expire_str = datetime.fromtimestamp(expire_ts).strftime("%d/%m/%Y %H:%M:%S") if expire_ts > 0 else "-"
            leases.append({
                "address": row.get("address", ""),
                "hwaddr": row.get("hwaddr", ""),
                "hostname": row.get("hostname", "") or "(sem hostname)",
                "expire": expire_str,
                "state": "Ativo" if row.get("state", "0") == "0" else f"Estado {row.get('state')}",
            })
    except Exception:
        pass
    return leases


def apply_kea_configuration():
    reservations = []
    for res in DhcpReservation.objects.all().order_by("ip_address"):
        reservations.append({
            "hw-address": res.mac_address.lower(),
            "ip-address": res.ip_address,
            "hostname": res.hostname,
        })

    kea_config = {
        "Dhcp4": {
            "interfaces-config": {
                "interfaces": ["enp0s8"],
            },
            "control-socket": {
                "socket-type": "unix",
                "socket-name": "/run/kea/kea4-ctrl-socket",
            },
            "lease-database": {
                "type": "memfile",
                "persist": True,
                "name": "/var/lib/kea/kea-leases4.csv",
                "lfc-interval": 3600,
            },
            "renew-timer": 900,
            "rebind-timer": 1800,
            "valid-lifetime": 3600,
            "option-data": [
                {"name": "domain-name-servers", "data": "192.168.100.10"},
                {"name": "domain-name", "data": "empresa.test"},
            ],
            "subnet4": [
                {
                    "id": 1,
                    "subnet": "192.168.100.0/24",
                    "pools": [
                        {"pool": "192.168.100.100 - 192.168.100.150"}
                    ],
                    "reservations": reservations,
                }
            ],
            "loggers": [
                {
                    "name": "kea-dhcp4",
                    "output_options": [{"output": "syslog"}],
                    "severity": "INFO",
                    "debuglevel": 0,
                }
            ],
        }
    }

    conf_path = "/etc/kea/kea-dhcp4.conf"
    old_conf = open(conf_path, "r", encoding="utf-8").read() if os.path.exists(conf_path) else ""
    new_json = json.dumps(kea_config, indent=2) + "\\n"

    try:
        _write_root_file(conf_path, new_json)
        chk = subprocess.run(["sudo", "/usr/sbin/kea-dhcp4", "-t", conf_path], capture_output=True, text=True, timeout=5)
        if chk.returncode != 0:
            raise RuntimeError(f"kea-dhcp4 -t falhou: {chk.stderr or chk.stdout}")

        subprocess.run(["sudo", "/usr/bin/systemctl", "restart", "kea-dhcp4-server"], check=True, timeout=10)
        return True, "Configuracao Kea DHCPv4 validada e aplicada na interface enp0s8."
    except Exception as exc:
        if old_conf:
            _write_root_file(conf_path, old_conf)
        return False, str(exc)


# ==================== SAMBA / SMB (OPCAO 9) ====================

def ensure_default_samba_shares():
    if SambaShare.objects.count() == 0:
        SambaShare.objects.get_or_create(
            name="departamentos",
            defaults={
                "path": "/srv/samba/departamentos",
                "comment": "Compartilhamento Departamental",
                "valid_users": "ronald",
                "read_only": False,
                "browseable": True,
                "created_by": "sistema",
            },
        )


def apply_samba_configuration():
    ensure_default_samba_shares()
    shares = list(SambaShare.objects.all().order_by("name"))

    lines = [
        "[global]",
        "   workgroup = EMPRESA",
        "   server string = Servidor de Arquivos N2 - Campus Acopiara",
        "   server role = standalone server",
        "   interfaces = 127.0.0.0/8 192.168.100.10/24",
        "   bind interfaces only = yes",
        "   security = user",
        "   map to guest = Never",
        "   log file = /var/log/samba/log.%m",
        "   max log size = 1000",
        "",
    ]

    for sh in shares:
        subprocess.run(["sudo", "/usr/bin/mkdir", "-p", sh.path], check=False, timeout=5)
        subprocess.run(["sudo", "/usr/bin/chown", "-R", "ronald:ronald", sh.path], check=False, timeout=5)
        subprocess.run(["sudo", "/usr/bin/chmod", "-R", "0775", sh.path], check=False, timeout=5)

        lines.extend([
            f"[{sh.name}]",
            f"   comment = {sh.comment}",
            f"   path = {sh.path}",
            f"   browseable = {'yes' if sh.browseable else 'no'}",
            f"   read only = {'yes' if sh.read_only else 'no'}",
            f"   valid users = {sh.valid_users}",
            "   create mask = 0664",
            "   directory mask = 0775",
            "",
        ])

    smb_path = "/etc/samba/smb.conf"
    old_smb = open(smb_path, "r", encoding="utf-8").read() if os.path.exists(smb_path) else ""

    try:
        _write_root_file(smb_path, "\\n".join(lines))
        chk = subprocess.run(["sudo", "/usr/bin/testparm", "-s"], capture_output=True, text=True, timeout=5)
        if chk.returncode != 0:
            raise RuntimeError(f"testparm falhou: {chk.stderr or chk.stdout}")

        subprocess.run(["sudo", "/usr/bin/systemctl", "restart", "smbd", "nmbd"], check=True, timeout=10)
        return True, "Configuracao Samba validada com testparm e aplicada com sucesso."
    except Exception as exc:
        if old_smb:
            _write_root_file(smb_path, old_smb)
        return False, str(exc)


def list_samba_users():
    try:
        res = subprocess.run(["sudo", "/usr/bin/pdbedit", "-L"], capture_output=True, text=True, timeout=5)
        users = []
        for line in res.stdout.splitlines():
            if ":" in line:
                parts = line.split(":")
                users.append({"username": parts[0], "uid": parts[1], "full_name": parts[2] if len(parts) > 2 else parts[0]})
        return users
    except Exception:
        return []


def create_or_update_samba_user(username: str, password: str):
    clean_user = re.sub(r"[^a-zA-Z0-9_-]", "", username.strip())
    if not clean_user or len(password) < 4:
        return False, "Informe um usuario Linux valido do servidor e senha com ao menos 4 caracteres."
    try:
        res = subprocess.run(
            ["sudo", "/usr/bin/smbpasswd", "-a", "-s", clean_user],
            input=f"{password}\\n{password}\\n",
            capture_output=True,
            text=True,
            timeout=6,
        )
        if res.returncode != 0:
            return False, f"Falha no smbpasswd (verifique se '{clean_user}' existe no Linux): {res.stderr.strip()}"
        subprocess.run(["sudo", "/usr/bin/smbpasswd", "-e", clean_user], check=False, timeout=5)
        return True, f"Credencial SMB configurada e habilitada para '{clean_user}'."
    except Exception as exc:
        return False, str(exc)


def get_samba_status():
    try:
        res = subprocess.run(["sudo", "/usr/bin/smbstatus", "-b"], capture_output=True, text=True, timeout=5)
        return res.stdout.strip() or "Nenhuma sessao SMB ativa no momento."
    except Exception as exc:
        return f"Nao foi possivel ler smbstatus: {exc}"


# ==================== VDI (AGENTE HOST-ONLY WINDOWS) ====================

def _vdi_headers():
    return {
        "Authorization": f"Bearer {settings.VDI_AGENT_TOKEN}",
        "Content-Type": "application/json",
    }


def _extract_agent_error(resp):
    try:
        data = resp.json()
        return data.get("detail", resp.text)
    except Exception:
        return resp.text or f"HTTP {resp.status_code}"


def vdi_health():
    try:
        resp = requests.get(f"{settings.VDI_AGENT_URL}/health", timeout=3)
        if resp.status_code == 200:
            return True, resp.json()
        return False, {"detail": f"HTTP {resp.status_code}"}
    except Exception as exc:
        return False, {"detail": str(exc)}


def vdi_inventory():
    try:
        resp = requests.get(f"{settings.VDI_AGENT_URL}/inventory", headers=_vdi_headers(), timeout=8)
        if resp.status_code == 200:
            return True, resp.json()
        return False, _extract_agent_error(resp)
    except Exception as exc:
        return False, f"Agente VDI inacessivel em {settings.VDI_AGENT_URL}: {exc}"


def get_next_rdp_port():
    used_ports = set(VdiInstance.objects.values_list("rdp_port", flat=True))
    for port in range(3391, 3500):
        if port not in used_ports:
            return port
    return 3391


def vdi_provision(instance_name: str, owner: str, profile: str, rdp_port: int):
    payload = {
        "instance_name": instance_name.strip().upper(),
        "owner": owner.strip(),
        "profile": profile,
        "rdp_port": int(rdp_port),
    }
    try:
        resp = requests.post(
            f"{settings.VDI_AGENT_URL}/vms/provision",
            headers=_vdi_headers(),
            json=payload,
            timeout=190,
        )
        if resp.status_code == 200:
            return True, resp.json()
        return False, _extract_agent_error(resp)
    except Exception as exc:
        return False, f"Erro de comunicacao com agente VDI: {exc}"


def vdi_stop(instance_name: str, force: bool = False):
    try:
        resp = requests.post(
            f"{settings.VDI_AGENT_URL}/vms/{instance_name}/stop",
            headers=_vdi_headers(),
            json={"force": force},
            timeout=35,
        )
        if resp.status_code == 200:
            return True, resp.json()
        return False, _extract_agent_error(resp)
    except Exception as exc:
        return False, f"Erro ao desligar VM VDI: {exc}"


def vdi_delete(instance_name: str):
    try:
        resp = requests.delete(
            f"{settings.VDI_AGENT_URL}/vms/{instance_name}",
            headers=_vdi_headers(),
            timeout=95,
        )
        if resp.status_code == 200:
            return True, resp.json()
        return False, _extract_agent_error(resp)
    except Exception as exc:
        return False, f"Erro ao excluir VM VDI: {exc}"
''')

# 5. dashboard/urls.py
write_file("dashboard/urls.py", '''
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
    path("arquivos/download/<str:nome>/", views.download_view, name="download"),
    path("email/", views.email_view, name="email"),
    path("ssh/", views.ssh_view, name="ssh"),
    path("logs/", views.logs_view, name="logs"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
]
''')

# 6. dashboard/views.py
write_file("dashboard/views.py", '''
import datetime
import ipaddress
import os
import re
import smtplib
import subprocess
from email.mime.text import MIMEText

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import redirect, render

from .models import AuditLog, DhcpReservation, DnsRecord, SambaShare, VdiInstance
from .services import (
    apply_bind9_configuration,
    apply_kea_configuration,
    apply_samba_configuration,
    control_system_service,
    create_or_update_samba_user,
    ensure_default_dns_records,
    ensure_default_samba_shares,
    get_all_services_status,
    get_kea_leases,
    get_next_rdp_port,
    get_samba_status,
    get_system_metrics,
    list_samba_users,
    log_audit,
    test_dns_query,
    test_http_latency,
    trigger_ssh_recovery,
    vdi_delete,
    vdi_health,
    vdi_inventory,
    vdi_provision,
    vdi_stop,
)


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        uname = request.POST.get("username", "").strip()
        user = authenticate(request, username=uname, password=request.POST.get("password"))
        if user is not None:
            login(request, user)
            log_audit(request, "AUTENTICACAO", "LOGIN", target=uname, status="SUCESSO", details="Login realizado no Console N2.")
            return redirect("dashboard")
        log_audit(request, "AUTENTICACAO", "LOGIN", target=uname, status="NEGADO", details="Credenciais invalidas.", username_override=uname or "desconhecido")
        messages.error(request, "Usuário ou senha inválidos.")
    return render(request, "dashboard/login.html")


def logout_view(request):
    if request.user.is_authenticated:
        log_audit(request, "AUTENTICACAO", "LOGOUT", target=request.user.username, status="SUCESSO", details="Sessao encerrada.")
    logout(request)
    return redirect("login")


def get_user_role(user):
    user_groups = list(user.groups.values_list("name", flat=True))
    if "Administrador" in user_groups or user.is_superuser or user.username == "admin_n2":
        return "Administrador"
    elif "Operador" in user_groups or user.username == "operador_n2":
        return "Operador"
    return "Leitor"


def check_is_admin(user):
    return get_user_role(user) == "Administrador"


def check_can_write(user):
    return get_user_role(user) in ["Administrador", "Operador"]


def base_context(request, active_menu=""):
    return {
        "server_ip": "192.168.100.10",
        "role": get_user_role(request.user),
        "username": request.user.username,
        "active_menu": active_menu,
    }


@login_required(login_url="login")
def dashboard_view(request):
    metrics = get_system_metrics()
    services = get_all_services_status()
    vdi_ok, _ = vdi_health()
    recent_audits = AuditLog.objects.all()[:6]
    ctx = base_context(request, "dashboard")
    ctx.update({
        "metrics": metrics,
        "services": services,
        "vdi_online": vdi_ok,
        "recent_audits": recent_audits,
        "dns_count": DnsRecord.objects.count(),
        "dhcp_count": DhcpReservation.objects.count(),
        "samba_count": SambaShare.objects.count(),
        "vdi_count": VdiInstance.objects.count(),
    })
    return render(request, "dashboard/index.html", ctx)


@login_required(login_url="login")
def api_metrics_view(request):
    m = get_system_metrics()
    lat = test_http_latency()
    return JsonResponse({
        "metrics": {
            "cpu": f"{m['cpu']} %",
            "memory": f"{m['ram_used']} / {m['ram_total']} GB",
            "disk": f"{m['disk_used']} / {m['disk_total']} GB",
            "uptime": f"{m['uptime_h']} h",
            "latency": f"{lat['time_ms']} ms",
        },
        "updated_at": datetime.datetime.now().strftime("%H:%M:%S"),
    })


@login_required(login_url="login")
def servicos_view(request):
    ctx = base_context(request, "servicos")
    ctx["services"] = get_all_services_status()
    return render(request, "dashboard/servicos.html", ctx)


@login_required(login_url="login")
def servicos_action_view(request):
    if request.method != "POST":
        return redirect("servicos")
    service_id = request.POST.get("service_id", "")
    action = request.POST.get("action", "")

    if not check_can_write(request.user):
        log_audit(request, "SERVICOS", f"SERVICE_{action.upper()}", target=service_id, status="NEGADO", details="Perfil Leitor bloqueado.")
        messages.error(request, "Acesso negado: Perfil de Leitor não pode alterar serviços.")
        return redirect("servicos")

    if service_id == "ssh" and action == "stop" and request.POST.get("confirm_ssh") != "1":
        messages.warning(request, "Operação crítica: confirme explicitamente a parada do OpenSSH ou use o botão de recuperação local.")
        return redirect("servicos")

    ok, msg = control_system_service(service_id, action)
    log_audit(request, "SERVICOS", f"SERVICE_{action.upper()}", target=service_id, status="SUCESSO" if ok else "ERRO", details=msg)
    if ok:
        messages.success(request, msg)
    else:
        messages.error(request, msg)
    return redirect("servicos")


@login_required(login_url="login")
def recuperar_ssh_view(request):
    if request.method == "POST":
        if not check_can_write(request.user):
            log_audit(request, "SERVICOS", "RECOVER_SSH", target="ssh", status="NEGADO", details="Perfil Leitor bloqueado.")
            messages.error(request, "Acesso negado.")
            return redirect("servicos")
        ok, msg = trigger_ssh_recovery()
        log_audit(request, "SERVICOS", "RECOVER_SSH", target="ssh", status="SUCESSO" if ok else "ERRO", details=msg)
        if ok:
            messages.success(request, msg)
        else:
            messages.error(request, msg)
    return redirect("servicos")


# ==================== DNS (BIND 9) ====================

@login_required(login_url="login")
def dns_view(request):
    ensure_default_dns_records()
    dig_result = None
    tested_fqdn = "console.empresa.test"

    if request.method == "POST":
        op = request.POST.get("op", "")
        if op == "test_dig":
            tested_fqdn = request.POST.get("fqdn", "console.empresa.test")
            dig_result = test_dns_query(tested_fqdn)
        elif not check_can_write(request.user):
            log_audit(request, "DNS", op.upper(), target=request.POST.get("hostname", ""), status="NEGADO", details="Perfil Leitor bloqueado.")
            messages.error(request, "Acesso negado: Perfil de Leitor não tem permissão para alterar zonas DNS.")
            return redirect("dns")
        elif op == "save":
            hostname = request.POST.get("hostname", "").strip().lower()
            record_type = request.POST.get("record_type", "A").strip().upper()
            target_value = request.POST.get("target_value", "").strip()
            create_ptr = request.POST.get("create_ptr") == "on"

            if not re.match(r"^[a-z0-9-]{1,63}$", hostname):
                messages.error(request, "Hostname inválido. Use apenas letras minúsculas, números ou hífen (ex: app, portal).")
                return redirect("dns")

            if record_type == "A":
                try:
                    ipaddress.IPv4Address(target_value)
                except ValueError:
                    messages.error(request, "Endereço IPv4 inválido para registro do tipo A.")
                    return redirect("dns")
            elif record_type == "CNAME":
                if not re.match(r"^[a-z0-9.-]{2,120}$", target_value):
                    messages.error(request, "Destino inválido para registro CNAME.")
                    return redirect("dns")
                create_ptr = False
            else:
                messages.error(request, "Tipo de registro inválido.")
                return redirect("dns")

            DnsRecord.objects.update_or_create(
                hostname=hostname,
                defaults={
                    "record_type": record_type,
                    "target_value": target_value,
                    "create_ptr": create_ptr,
                    "created_by": request.user.username,
                },
            )
            ok, msg = apply_bind9_configuration()
            log_audit(request, "DNS", "UPSERT_RECORD", target=f"{hostname}.empresa.test", status="SUCESSO" if ok else "ERRO", details=f"{record_type} -> {target_value} | {msg}")
            if ok:
                messages.success(request, f"Registro {hostname}.empresa.test salvo! {msg}")
            else:
                messages.error(request, f"Falha ao aplicar BIND 9 (rollback executado): {msg}")
            return redirect("dns")

        elif op == "delete":
            rec_id = request.POST.get("record_id")
            rec = DnsRecord.objects.filter(id=rec_id).first()
            if rec:
                if rec.hostname in {"ns1", "console"}:
                    messages.error(request, "Registros críticos (ns1, console) são protegidos contra exclusão.")
                    return redirect("dns")
                fqdn = f"{rec.hostname}.empresa.test"
                rec.delete()
                ok, msg = apply_bind9_configuration()
                log_audit(request, "DNS", "DELETE_RECORD", target=fqdn, status="SUCESSO" if ok else "ERRO", details=msg)
                if ok:
                    messages.success(request, f"Registro {fqdn} removido. {msg}")
                else:
                    messages.error(request, f"Erro ao recarregar BIND 9: {msg}")
            return redirect("dns")

    ctx = base_context(request, "dns")
    ctx.update({
        "records": DnsRecord.objects.all(),
        "dig_result": dig_result,
        "tested_fqdn": tested_fqdn,
    })
    return render(request, "dashboard/dns.html", ctx)


# ==================== DHCP (KEA DHCPv4) ====================

@login_required(login_url="login")
def dhcp_view(request):
    if request.method == "POST":
        op = request.POST.get("op", "")
        if not check_can_write(request.user):
            log_audit(request, "DHCP", op.upper(), target=request.POST.get("mac_address", ""), status="NEGADO", details="Perfil Leitor bloqueado.")
            messages.error(request, "Acesso negado: Perfil de Leitor não tem permissão para alterar reservas DHCP.")
            return redirect("dhcp")

        if op == "save":
            hostname = re.sub(r"[^a-zA-Z0-9-]", "", request.POST.get("hostname", "").strip().lower())
            mac_raw = request.POST.get("mac_address", "").strip().lower().replace("-", ":")
            ip_str = request.POST.get("ip_address", "").strip()
            desc = request.POST.get("description", "").strip()

            if not hostname:
                messages.error(request, "Informe um hostname válido para a reserva.")
                return redirect("dhcp")
            if not re.match(r"^([0-9a-f]{2}:){5}[0-9a-f]{2}$", mac_raw):
                messages.error(request, "Endereço MAC inválido. Use o formato aa:bb:cc:dd:ee:ff.")
                return redirect("dhcp")
            try:
                ip_obj = ipaddress.IPv4Address(ip_str)
                net = ipaddress.IPv4Network("192.168.100.0/24")
                if ip_obj not in net or ip_str in {"192.168.100.0", "192.168.100.10", "192.168.100.255"}:
                    raise ValueError("IP fora da faixa utilizável da rede interna.")
            except ValueError as e:
                messages.error(request, f"IP inválido: {e}")
                return redirect("dhcp")

            DhcpReservation.objects.update_or_create(
                mac_address=mac_raw,
                defaults={
                    "hostname": hostname,
                    "ip_address": ip_str,
                    "description": desc,
                    "created_by": request.user.username,
                },
            )
            ok, msg = apply_kea_configuration()
            log_audit(request, "DHCP", "UPSERT_RESERVATION", target=f"{hostname} ({mac_raw} -> {ip_str})", status="SUCESSO" if ok else "ERRO", details=msg)
            if ok:
                messages.success(request, f"Reserva DHCP salva! {msg}")
            else:
                messages.error(request, f"Erro no Kea DHCPv4 (rollback executado): {msg}")
            return redirect("dhcp")

        elif op == "delete":
            res_id = request.POST.get("reservation_id")
            obj = DhcpReservation.objects.filter(id=res_id).first()
            if obj:
                target_label = f"{obj.hostname} ({obj.mac_address})"
                obj.delete()
                ok, msg = apply_kea_configuration()
                log_audit(request, "DHCP", "DELETE_RESERVATION", target=target_label, status="SUCESSO" if ok else "ERRO", details=msg)
                if ok:
                    messages.success(request, f"Reserva {target_label} removida. {msg}")
                else:
                    messages.error(request, f"Erro ao reiniciar Kea: {msg}")
            return redirect("dhcp")

    ctx = base_context(request, "dhcp")
    ctx.update({
        "reservations": DhcpReservation.objects.all(),
        "leases": get_kea_leases(),
    })
    return render(request, "dashboard/dhcp.html", ctx)


# ==================== SAMBA / SMB (OPCAO 9) ====================

@login_required(login_url="login")
def samba_view(request):
    ensure_default_samba_shares()
    if request.method == "POST":
        op = request.POST.get("op", "")
        if not check_can_write(request.user):
            log_audit(request, "SAMBA", op.upper(), target=request.POST.get("name", ""), status="NEGADO", details="Perfil Leitor bloqueado.")
            messages.error(request, "Acesso negado: Perfil de Leitor não tem permissão para gerenciar o Samba.")
            return redirect("samba")

        if op == "save_share":
            name = re.sub(r"[^a-zA-Z0-9_-]", "", request.POST.get("name", "").strip().lower())
            comment = request.POST.get("comment", "Compartilhamento Interno").strip()
            valid_users = request.POST.get("valid_users", "ronald").strip() or "ronald"
            read_only = request.POST.get("read_only") == "on"

            if not name:
                messages.error(request, "Nome de compartilhamento inválido.")
                return redirect("samba")

            share_path = f"/srv/samba/{name}"
            SambaShare.objects.update_or_create(
                name=name,
                defaults={
                    "path": share_path,
                    "comment": comment,
                    "valid_users": valid_users,
                    "read_only": read_only,
                    "browseable": True,
                    "created_by": request.user.username,
                },
            )
            ok, msg = apply_samba_configuration()
            log_audit(request, "SAMBA", "UPSERT_SHARE", target=f"\\\\192.168.100.10\\{name}", status="SUCESSO" if ok else "ERRO", details=msg)
            if ok:
                messages.success(request, f"Compartilhamento [{name}] publicado! {msg}")
            else:
                messages.error(request, f"Erro ao aplicar Samba (rollback executado): {msg}")
            return redirect("samba")

        elif op == "delete_share":
            sh_id = request.POST.get("share_id")
            sh = SambaShare.objects.filter(id=sh_id).first()
            if sh:
                if sh.name == "departamentos":
                    messages.error(request, "O compartilhamento base 'departamentos' é protegido.")
                    return redirect("samba")
                sh_name = sh.name
                sh.delete()
                ok, msg = apply_samba_configuration()
                log_audit(request, "SAMBA", "DELETE_SHARE", target=sh_name, status="SUCESSO" if ok else "ERRO", details=msg)
                if ok:
                    messages.success(request, f"Compartilhamento [{sh_name}] removido. {msg}")
                else:
                    messages.error(request, msg)
            return redirect("samba")

        elif op == "save_smb_user":
            smb_user = request.POST.get("smb_username", "")
            smb_pass = request.POST.get("smb_password", "")
            ok, msg = create_or_update_samba_user(smb_user, smb_pass)
            log_audit(request, "SAMBA", "SET_SMB_PASSWORD", target=smb_user, status="SUCESSO" if ok else "ERRO", details=msg)
            if ok:
                messages.success(request, msg)
            else:
                messages.error(request, msg)
            return redirect("samba")

    ctx = base_context(request, "samba")
    ctx.update({
        "shares": SambaShare.objects.all(),
        "smb_users": list_samba_users(),
        "smb_status": get_samba_status(),
    })
    return render(request, "dashboard/samba.html", ctx)


# ==================== VDI (ORQUESTRADOR VIRTUALBOX HOST) ====================

@login_required(login_url="login")
def vdi_view(request):
    if request.method == "POST":
        op = request.POST.get("op", "")
        if not check_can_write(request.user):
            log_audit(request, "VDI", op.upper(), target=request.POST.get("instance_name", ""), status="NEGADO", details="Perfil Leitor bloqueado.")
            messages.error(request, "Acesso negado: Perfil de Leitor não tem permissão para operar instâncias VDI.")
            return redirect("vdi")

        if op == "provision":
            suffix = re.sub(r"[^A-Z0-9_-]", "", request.POST.get("suffix", "").strip().upper())
            instance_name = suffix if suffix.startswith("LAB-") else f"LAB-{suffix}"
            owner = request.POST.get("owner", "").strip() or request.user.username
            profile = request.POST.get("profile", "perfil-leve")
            rdp_port = get_next_rdp_port()

            ok, data = vdi_provision(instance_name, owner, profile, rdp_port)
            if ok:
                vm_info = data.get("vm", {})
                VdiInstance.objects.update_or_create(
                    instance_name=instance_name,
                    defaults={
                        "owner": owner,
                        "profile": profile,
                        "rdp_port": rdp_port,
                        "status": vm_info.get("state", "running").upper(),
                        "uuid": vm_info.get("uuid", ""),
                        "created_by": request.user.username,
                    },
                )
                msg = f"Instância {instance_name} provisionada e iniciada (RDP porta {rdp_port})."
                log_audit(request, "VDI", "PROVISION_VM", target=instance_name, status="SUCESSO", details=msg)
                messages.success(request, msg)
            else:
                log_audit(request, "VDI", "PROVISION_VM", target=instance_name, status="ERRO", details=str(data))
                messages.error(request, f"Falha ao provisionar VDI: {data}")
            return redirect("vdi")

        elif op == "stop":
            vm_name = request.POST.get("instance_name", "")
            force = request.POST.get("force") == "1"
            ok, data = vdi_stop(vm_name, force=force)
            if ok:
                VdiInstance.objects.filter(instance_name=vm_name).update(status="POWEROFF" if force else "STOPPING")
                msg = f"Sinal de desligamento ({'forçado' if force else 'ACPI'}) enviado para {vm_name}."
                log_audit(request, "VDI", "STOP_VM", target=vm_name, status="SUCESSO", details=msg)
                messages.success(request, msg)
            else:
                log_audit(request, "VDI", "STOP_VM", target=vm_name, status="ERRO", details=str(data))
                messages.error(request, f"Erro ao desligar VDI: {data}")
            return redirect("vdi")

        elif op == "delete":
            if not check_is_admin(request.user):
                log_audit(request, "VDI", "DELETE_VM", target=request.POST.get("instance_name", ""), status="NEGADO", details="Apenas Administrador pode remover VMs.")
                messages.error(request, "Acesso negado: Apenas Administrador pode excluir instâncias VDI.")
                return redirect("vdi")
            vm_name = request.POST.get("instance_name", "")
            ok, data = vdi_delete(vm_name)
            if ok:
                VdiInstance.objects.filter(instance_name=vm_name).delete()
                msg = f"Instância {vm_name} desligada e removida do VirtualBox."
                log_audit(request, "VDI", "DELETE_VM", target=vm_name, status="SUCESSO", details=msg)
                messages.success(request, msg)
            else:
                log_audit(request, "VDI", "DELETE_VM", target=vm_name, status="ERRO", details=str(data))
                messages.error(request, f"Erro ao excluir VDI: {data}")
            return redirect("vdi")

    inv_ok, inv_data = vdi_inventory()
    remote_vms = inv_data.get("vms", []) if inv_ok else []
    remote_map = {v["name"].upper(): v for v in remote_vms}

    # Sincroniza estado real do VirtualBox com o banco local
    for inst in VdiInstance.objects.all():
        r = remote_map.get(inst.instance_name.upper())
        if r:
            new_st = "RUNNING" if r.get("running") else "POWEROFF"
            if inst.status != new_st or (not inst.uuid and r.get("uuid")):
                inst.status = new_st
                inst.uuid = r.get("uuid", inst.uuid)
                inst.save(update_fields=["status", "uuid"])

    ctx = base_context(request, "vdi")
    ctx.update({
        "agent_online": inv_ok,
        "inventory": inv_data if inv_ok else None,
        "agent_error": None if inv_ok else inv_data,
        "instances": VdiInstance.objects.all(),
        "remote_vms": remote_vms,
        "next_rdp_port": get_next_rdp_port(),
    })
    return render(request, "dashboard/vdi.html", ctx)


# ==================== AUDITORIA (PARTE 2) ====================

@login_required(login_url="login")
def auditoria_view(request):
    qs = AuditLog.objects.all()
    mod_filter = request.GET.get("module", "").strip()
    status_filter = request.GET.get("status", "").strip()
    if mod_filter:
        qs = qs.filter(module=mod_filter)
    if status_filter:
        qs = qs.filter(status=status_filter)

    ctx = base_context(request, "auditoria")
    ctx.update({
        "logs": qs[:100],
        "mod_filter": mod_filter,
        "status_filter": status_filter,
        "modules": ["AUTENTICACAO", "SERVICOS", "DNS", "DHCP", "SAMBA", "VDI", "ARQUIVOS", "EMAIL", "SSH"],
    })
    return render(request, "dashboard/auditoria.html", ctx)


# ==================== MODULOS PARTE 1 PRESERVADOS ====================

@login_required(login_url="login")
def arquivos_view(request):
    pasta = "/srv/portal/arquivos" if os.path.exists("/srv/portal/arquivos") else "."
    if request.method == "POST":
        if not check_can_write(request.user):
            log_audit(request, "ARQUIVOS", "UPLOAD", status="NEGADO", details="Perfil Leitor bloqueado.")
            messages.error(request, "Acesso negado: Perfil de Leitor não tem permissão para enviar arquivos.")
            return redirect("arquivos")
        if request.FILES.get("arquivo"):
            f = request.FILES["arquivo"]
            with open(os.path.join(pasta, f.name), "wb+") as dest:
                for chunk in f.chunks():
                    dest.write(chunk)
            log_audit(request, "ARQUIVOS", "UPLOAD", target=f.name, status="SUCESSO", details="Arquivo publicado no portal/FTP.")
            messages.success(request, f"Arquivo {f.name} enviado via FTP com sucesso")
            return redirect("arquivos")

    arquivos_lista = []
    if os.path.exists(pasta):
        for nome in os.listdir(pasta):
            caminho = os.path.join(pasta, nome)
            if os.path.isfile(caminho):
                tamanho_mb = round(os.path.getsize(caminho) / (1024 * 1024), 2)
                tamanho_str = f"{tamanho_mb} MB" if tamanho_mb >= 0.1 else f"{round(os.path.getsize(caminho)/1024, 1)} KB"
                http_url = f"http://192.168.100.10/arquivos/{nome}"
                arquivos_lista.append({"nome": nome, "tamanho": tamanho_str, "http_url": http_url})
    ctx = base_context(request, "arquivos")
    ctx["arquivos"] = arquivos_lista
    return render(request, "dashboard/arquivos.html", ctx)


@login_required(login_url="login")
def download_view(request, nome):
    pasta = "/srv/portal/arquivos" if os.path.exists("/srv/portal/arquivos") else "."
    caminho = os.path.join(pasta, nome)
    if os.path.exists(caminho) and os.path.isfile(caminho):
        return FileResponse(open(caminho, "rb"), as_attachment=True, filename=nome)
    raise Http404("Arquivo não encontrado")


def parse_mail_file(filepath):
    emails = []
    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            raw_msgs = content.split("From ")
            for msg in raw_msgs:
                if msg.strip():
                    lines = msg.splitlines()
                    de = next((l.replace("From:", "").strip() for l in lines if l.startswith("From:")), "Desconhecido")
                    para = next((l.replace("To:", "").strip() for l in lines if l.startswith("To:")), "Desconhecido")
                    assunto = next((l.replace("Subject:", "").strip() for l in lines if l.startswith("Subject:")), "Sem Assunto")
                    data = next((l.replace("Date:", "").strip() for l in lines if l.startswith("Date:")), "")
                    de_clean = de.split("<")[-1].replace(">", "") if "<" in de else de
                    emails.append({"de": de, "de_clean": de_clean, "para": para, "assunto": assunto, "data": data})
        except Exception:
            pass
    return emails


@login_required(login_url="login")
def email_view(request):
    if request.method == "POST":
        if not check_can_write(request.user):
            log_audit(request, "EMAIL", "SEND_EMAIL", status="NEGADO", details="Perfil Leitor bloqueado.")
            messages.error(request, "Acesso negado: Perfil de Leitor não tem permissão para enviar e-mails.")
            return redirect("email")
        para = request.POST.get("para")
        assunto = request.POST.get("assunto")
        corpo = request.POST.get("mensagem")
        if para and assunto and corpo:
            try:
                msg = MIMEText(corpo)
                msg["Subject"] = assunto
                msg["From"] = f"{request.user.username}@localhost"
                msg["To"] = para
                with smtplib.SMTP("127.0.0.1", 25, timeout=5) as s:
                    s.sendmail(f"{request.user.username}@localhost", [para], msg.as_string())
                log_audit(request, "EMAIL", "SEND_EMAIL", target=para, status="SUCESSO", details=f"Assunto: {assunto}")
                messages.success(request, f"E-mail enviado para {para} com sucesso")
            except Exception as e:
                log_audit(request, "EMAIL", "SEND_EMAIL", target=para, status="ERRO", details=str(e))
                messages.error(request, f"Erro ao enviar e-mail via SMTP: {e}")
        return redirect("email")

    inbox_emails = parse_mail_file(f"/var/mail/{request.user.username}")
    if not inbox_emails:
        inbox_emails = parse_mail_file("/var/mail/ronald") + parse_mail_file("/var/mail/suporte") + parse_mail_file("/var/mail/admin_n2")

    reply_to = request.GET.get("reply_to", "")
    reply_subject = request.GET.get("reply_subject", "")
    if reply_subject and not reply_subject.startswith("Re:"):
        reply_subject = f"Re: {reply_subject}"

    ctx = base_context(request, "email")
    ctx.update({
        "emails": inbox_emails,
        "reply_to": reply_to,
        "reply_subject": reply_subject,
    })
    return render(request, "dashboard/email.html", ctx)


@login_required(login_url="login")
def ssh_view(request):
    if request.method == "POST":
        if not check_is_admin(request.user):
            log_audit(request, "SSH", "SET_HOSTNAME", status="NEGADO", details="Perfil sem permissao de Administrador.")
            messages.error(request, "Acesso negado: Perfil de Operador/Leitor não tem permissão para alterar o hostname.")
            return redirect("ssh")
        novo_hostname = request.POST.get("hostname")
        if novo_hostname:
            try:
                subprocess.run(["sudo", "hostnamectl", "set-hostname", novo_hostname], check=True)
                log_audit(request, "SSH", "SET_HOSTNAME", target=novo_hostname, status="SUCESSO", details="Hostname atualizado.")
                messages.success(request, f"Hostname alterado com sucesso para {novo_hostname}")
            except Exception as e:
                log_audit(request, "SSH", "SET_HOSTNAME", target=novo_hostname, status="ERRO", details=str(e))
                messages.error(request, f"Erro ao alterar hostname: {e}")
        return redirect("ssh")
    try:
        hostname_atual = subprocess.check_output(["hostname"], text=True).strip()
    except Exception:
        hostname_atual = "debian-n2"
    ctx = base_context(request, "ssh")
    ctx["hostname"] = hostname_atual
    return render(request, "dashboard/ssh.html", ctx)


@login_required(login_url="login")
def logs_view(request):
    log_lines = []
    try:
        res = subprocess.check_output(["sudo", "journalctl", "-n", "40", "--no-pager"], text=True)
        log_lines = res.strip().splitlines()
    except Exception as e:
        log_lines = [f"Erro ao carregar log: {e}"]
    ctx = base_context(request, "logs")
    ctx["log_lines"] = log_lines
    return render(request, "dashboard/logs.html", ctx)
''')

# 7. Templates HTML
write_file("dashboard/templates/dashboard/base.html", '''
<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Console Integrado de Serviços - N2 Final</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, sans-serif; }
        body { display: flex; min-height: 100vh; background-color: #f8fafc; color: #334155; }
        .sidebar { width: 255px; background-color: #15803d; color: white; display: flex; flex-direction: column; flex-shrink: 0; }
        .sidebar-header { padding: 1.2rem; background-color: #166534; display: flex; align-items: center; gap: 0.8rem; border-bottom: 1px solid #15803d; }
        .if-logo { background-color: #dc2626; color: white; font-weight: bold; padding: 4px 8px; border-radius: 4px; font-size: 0.85rem; text-align: center; line-height: 1.1; }
        .if-text { font-size: 0.7rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; line-height: 1.2; }
        .menu-section { padding: 0.6rem 1.25rem 0.25rem; font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.8px; color: #86efac; font-weight: 700; }
        .menu { list-style: none; padding: 0.5rem 0; flex: 1; }
        .menu li a { display: flex; align-items: center; gap: 0.7rem; padding: 0.62rem 1.25rem; color: #dcfce7; text-decoration: none; font-size: 0.88rem; font-weight: 500; transition: background 0.15s; }
        .menu li a:hover, .menu li.active a { background-color: #166534; color: white; border-left: 4px solid #86efac; }
        .main-content { flex: 1; display: flex; flex-direction: column; overflow-y: auto; }
        .topbar { background: white; padding: 0.8rem 1.5rem; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #e2e8f0; }
        .topbar-title { font-size: 0.88rem; color: #475569; font-weight: 700; }
        .topbar-badges { display: flex; gap: 0.7rem; align-items: center; flex-wrap: wrap; }
        .badge { background: #f1f5f9; border: 1px solid #cbd5e1; padding: 0.3rem 0.65rem; border-radius: 6px; font-size: 0.78rem; color: #334155; font-weight: 600; }
        .content { padding: 1.5rem; flex: 1; }
        .alert { padding: 0.85rem 1rem; border-radius: 8px; margin-bottom: 1rem; font-size: 0.88rem; font-weight: 500; }
        .alert-success { background: #dcfce7; color: #166534; border: 1px solid #86efac; }
        .alert-error { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }
        .alert-warning { background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; }
        .card { background: white; border-radius: 8px; padding: 1.35rem; border: 1px solid #e2e8f0; margin-bottom: 1.25rem; }
        .btn { padding: 0.5rem 0.95rem; border: none; border-radius: 6px; font-size: 0.85rem; font-weight: 600; cursor: pointer; text-decoration: none; display: inline-block; }
        .btn-primary { background: #15803d; color: white; }
        .btn-primary:hover { background: #166534; }
        .btn-secondary { background: #e2e8f0; color: #334155; }
        .btn-warning { background: #d97706; color: white; }
        .btn-danger { background: #dc2626; color: white; }
        .btn-sm { padding: 0.32rem 0.65rem; font-size: 0.78rem; }
        table { width: 100%; border-collapse: collapse; }
        th { background: #f8fafc; text-align: left; padding: 0.7rem; border-bottom: 2px solid #e2e8f0; font-size: 0.82rem; color: #475569; }
        td { padding: 0.7rem; border-bottom: 1px solid #f1f5f9; font-size: 0.86rem; }
        input[type="text"], input[type="password"], input[type="number"], select { padding: 0.5rem 0.7rem; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 0.86rem; }
        .pill { padding: 0.2rem 0.55rem; border-radius: 999px; font-size: 0.75rem; font-weight: 700; display: inline-block; }
        .pill-ok { background: #dcfce7; color: #166534; }
        .pill-err { background: #fee2e2; color: #991b1b; }
        .pill-warn { background: #fef3c7; color: #92400e; }
        .pill-info { background: #e0f2fe; color: #075985; }
    </style>
</head>
<body>
    <div class="sidebar">
        <div class="sidebar-header">
            <div class="if-logo">IF</div>
            <div class="if-text">INSTITUTO<br>FEDERAL<br>CEARÁ · ACOPIARA</div>
        </div>
        <ul class="menu">
            <div class="menu-section">Operação Central</div>
            <li class="{% if active_menu == 'dashboard' %}active{% endif %}"><a href="/dashboard/"><span>🟢</span> Visão geral</a></li>
            <li class="{% if active_menu == 'servicos' %}active{% endif %}"><a href="/servicos/"><span>⚙️</span> Serviços &amp; Daemons</a></li>
            <li class="{% if active_menu == 'auditoria' %}active{% endif %}"><a href="/auditoria/"><span>🛡️</span> Auditoria</a></li>

            <div class="menu-section">Infraestrutura &amp; VDI</div>
            <li class="{% if active_menu == 'dns' %}active{% endif %}"><a href="/dns/"><span>🌐</span> DNS (BIND 9)</a></li>
            <li class="{% if active_menu == 'dhcp' %}active{% endif %}"><a href="/dhcp/"><span>🔌</span> DHCP (Kea)</a></li>
            <li class="{% if active_menu == 'samba' %}active{% endif %}"><a href="/samba/"><span>📂</span> Samba / SMB</a></li>
            <li class="{% if active_menu == 'vdi' %}active{% endif %}"><a href="/vdi/"><span>🖥️</span> Orquestrador VDI</a></li>

            <div class="menu-section">Serviços Parte 1</div>
            <li class="{% if active_menu == 'arquivos' %}active{% endif %}"><a href="/arquivos/"><span>📁</span> Arquivos (FTP/HTTP)</a></li>
            <li class="{% if active_menu == 'email' %}active{% endif %}"><a href="/email/"><span>✉️</span> E-mail</a></li>
            <li class="{% if active_menu == 'ssh' %}active{% endif %}"><a href="/ssh/"><span>💻</span> Acesso SSH</a></li>
            <li class="{% if active_menu == 'logs' %}active{% endif %}"><a href="/logs/"><span>📋</span> Logs técnicos</a></li>
        </ul>
        <div style="padding: 1rem; border-top: 1px solid #166534;">
            <a href="/logout/" style="color: #dcfce7; text-decoration: none; font-size: 0.85rem; font-weight: 600;">🚪 Encerrar sessão</a>
        </div>
    </div>
    <div class="main-content">
        <div class="topbar">
            <div class="topbar-title">Console Integrado de Serviços <span style="font-size:0.75rem; color:#15803d; background:#dcfce7; padding:2px 8px; border-radius:4px; margin-left:8px;">Projeto Final N2</span></div>
            <div class="topbar-badges">
                <div class="badge">🖥 Debian · {{ server_ip|default:"192.168.100.10" }}</div>
                <div class="badge">🔗 Host-Only · 192.168.56.10</div>
                <div class="badge">👤 {{ username }} ({{ role }})</div>
            </div>
        </div>
        <div class="content">
            {% if messages %}
                {% for message in messages %}
                    <div class="alert {% if message.tags == 'success' %}alert-success{% elif message.tags == 'warning' %}alert-warning{% else %}alert-error{% endif %}">
                        {{ message }}
                    </div>
                {% endfor %}
            {% endif %}
            {% block content %}{% endblock %}
        </div>
    </div>
</body>
</html>
''')

write_file("dashboard/templates/dashboard/index.html", '''
{% extends 'dashboard/base.html' %}
{% block content %}
<h2>Visão Geral da Infraestrutura</h2>
<p style="color: #64748b; margin-bottom: 1.25rem;">Telemetria em tempo real do servidor Debian (192.168.100.10) e integração com o Host VDI (192.168.56.1)</p>

<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 1rem; margin-bottom: 1.25rem;">
    <div class="card" style="margin-bottom:0;">
        <div style="font-size:0.78rem; color:#64748b; font-weight:600;">CPU DO SERVIDOR</div>
        <div style="font-size:1.65rem; font-weight:700; color:#0f172a; margin-top:0.3rem;">{{ metrics.cpu }} %</div>
        <div style="font-size:0.78rem; color:#16a34a; margin-top:0.2rem;">Uptime: {{ metrics.uptime_h }} h</div>
    </div>
    <div class="card" style="margin-bottom:0;">
        <div style="font-size:0.78rem; color:#64748b; font-weight:600;">MEMÓRIA RAM</div>
        <div style="font-size:1.65rem; font-weight:700; color:#0f172a; margin-top:0.3rem;">{{ metrics.ram_used }} / {{ metrics.ram_total }} GB</div>
        <div style="font-size:0.78rem; color:#475569; margin-top:0.2rem;">Uso: {{ metrics.ram_percent }}%</div>
    </div>
    <div class="card" style="margin-bottom:0;">
        <div style="font-size:0.78rem; color:#64748b; font-weight:600;">DISCO LOCAL</div>
        <div style="font-size:1.65rem; font-weight:700; color:#0f172a; margin-top:0.3rem;">{{ metrics.disk_used }} / {{ metrics.disk_total }} GB</div>
        <div style="font-size:0.78rem; color:#475569; margin-top:0.2rem;">Ocupação: {{ metrics.disk_percent }}%</div>
    </div>
    <div class="card" style="margin-bottom:0;">
        <div style="font-size:0.78rem; color:#64748b; font-weight:600;">AGENTE VDI (HOST WINDOWS)</div>
        <div style="font-size:1.35rem; font-weight:700; margin-top:0.4rem;">
            {% if vdi_online %}<span style="color:#16a34a;">● Online</span>{% else %}<span style="color:#dc2626;">● Offline</span>{% endif %}
        </div>
        <div style="font-size:0.78rem; color:#475569; margin-top:0.3rem;">192.168.56.1:8765 · {{ vdi_count }} VM(s) VDI</div>
    </div>
</div>

<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 1.25rem;">
    <div class="card">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.8rem;">
            <h3>Daemons Monitorados</h3>
            <a href="/servicos/" class="btn btn-secondary btn-sm">Gerenciar</a>
        </div>
        <table>
            <thead><tr><th>Serviço</th><th>Camada</th><th>Estado</th></tr></thead>
            <tbody>
                {% for s in services %}
                <tr>
                    <td style="font-weight:600;">{{ s.name }}</td>
                    <td><span class="pill pill-info">{{ s.category }}</span></td>
                    <td>
                        {% if s.status == 'Ativo' %}
                            <span class="pill pill-ok">● Ativo</span>
                        {% else %}
                            <span class="pill pill-err">● {{ s.status }}</span>
                        {% endif %}
                    </td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>

    <div class="card">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.8rem;">
            <h3>Últimas Ações Auditadas</h3>
            <a href="/auditoria/" class="btn btn-secondary btn-sm">Ver todas</a>
        </div>
        <table>
            <thead><tr><th>Hora</th><th>Usuário</th><th>Ação</th><th>Status</th></tr></thead>
            <tbody>
                {% for a in recent_audits %}
                <tr>
                    <td>{{ a.timestamp|date:"H:i:s" }}</td>
                    <td>{{ a.username }}</td>
                    <td><strong>{{ a.module }}</strong> · {{ a.action }}</td>
                    <td>
                        {% if a.status == 'SUCESSO' %}<span class="pill pill-ok">SUCESSO</span>
                        {% elif a.status == 'NEGADO' %}<span class="pill pill-warn">NEGADO</span>
                        {% else %}<span class="pill pill-err">{{ a.status }}</span>{% endif %}
                    </td>
                </tr>
                {% empty %}
                <tr><td colspan="4" style="color:#64748b;">Nenhum registro de auditoria ainda.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</div>
{% endblock %}
''')

write_file("dashboard/templates/dashboard/servicos.html", '''
{% extends 'dashboard/base.html' %}
{% block content %}
<h2>Controle de Serviços e Daemons</h2>
<p style="color: #64748b; margin-bottom: 1.25rem;">Gerenciamento unificado dos serviços da Parte 1 e Parte 2 no Debian (192.168.100.10)</p>

<div class="card">
    <table>
        <thead>
            <tr>
                <th>Serviço</th>
                <th>Escopo</th>
                <th>Porta</th>
                <th>Estado Atual</th>
                <th>Ações Operacionais</th>
            </tr>
        </thead>
        <tbody>
            {% for s in services %}
            <tr>
                <td style="font-weight: 600;">{{ s.name }}</td>
                <td><span class="pill pill-info">{{ s.category }}</span></td>
                <td>{{ s.port }}</td>
                <td>
                    {% if s.status == 'Ativo' %}
                        <span class="pill pill-ok">● Ativo</span>
                    {% else %}
                        <span class="pill pill-err">● {{ s.status }}</span>
                    {% endif %}
                </td>
                <td>
                    <form method="post" action="/servicos/acao/" style="display:inline-flex; gap:0.4rem; align-items:center; flex-wrap:wrap;">
                        {% csrf_token %}
                        <input type="hidden" name="service_id" value="{{ s.id }}">
                        <button type="submit" name="action" value="start" class="btn btn-primary btn-sm">Iniciar</button>
                        <button type="submit" name="action" value="restart" class="btn btn-warning btn-sm">Reiniciar</button>
                        {% if s.id == 'ssh' %}
                            <label style="font-size:0.75rem; color:#991b1b; display:inline-flex; align-items:center; gap:3px;">
                                <input type="checkbox" name="confirm_ssh" value="1"> Confirmar parada SSH
                            </label>
                        {% endif %}
                        <button type="submit" name="action" value="stop" class="btn btn-danger btn-sm">Parar</button>
                    </form>
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>

<div class="card" style="border-left: 4px solid #15803d;">
    <h3 style="margin-bottom:0.4rem;">Recuperação Independente do OpenSSH (ADR-001)</h3>
    <p style="font-size:0.86rem; color:#475569; margin-bottom:0.8rem;">
        Caso o daemon <strong>ssh</strong> seja interrompido durante testes, esta ação aciona o gatilho local <code>systemd.path</code> diretamente no servidor sem depender de conexão SSH externa.
    </p>
    <form method="post" action="/servicos/recuperar-ssh/">
        {% csrf_token %}
        <button type="submit" class="btn btn-primary">🔄 Restaurar OpenSSH via Gatilho Local</button>
    </form>
</div>
{% endblock %}
''')

write_file("dashboard/templates/dashboard/dns.html", '''
{% extends 'dashboard/base.html' %}
{% block content %}
<h2>DNS Interno — BIND 9 (Zona empresa.test)</h2>
<p style="color: #64748b; margin-bottom: 1.25rem;">Gerenciamento de registros diretos (A / CNAME) e zona reversa <code>100.168.192.in-addr.arpa</code> com validação automática (<code>named-checkzone</code>).</p>

<div style="display: grid; grid-template-columns: 1.3fr 1fr; gap: 1.25rem;">
    <div class="card">
        <h3 style="margin-bottom:0.8rem;">Adicionar ou Atualizar Registro DNS</h3>
        <form method="post" style="display:grid; grid-template-columns: 1fr 120px 1fr; gap:0.6rem; align-items:end;">
            {% csrf_token %}
            <input type="hidden" name="op" value="save">
            <div>
                <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Hostname (.empresa.test)</label>
                <input type="text" name="hostname" placeholder="ex: app" required style="width:100%;">
            </div>
            <div>
                <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Tipo</label>
                <select name="record_type" style="width:100%;">
                    <option value="A">A (IPv4)</option>
                    <option value="CNAME">CNAME</option>
                </select>
            </div>
            <div>
                <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Destino (IP ou Alias)</label>
                <input type="text" name="target_value" placeholder="192.168.100.20" required style="width:100%;">
            </div>
            <div style="grid-column: span 2;">
                <label style="font-size:0.82rem;"><input type="checkbox" name="create_ptr" checked> Criar/atualizar registro reverso (PTR) automaticamente</label>
            </div>
            <div>
                <button type="submit" class="btn btn-primary" style="width:100%;">Salvar &amp; Recarregar Zona</button>
            </div>
        </form>
    </div>

    <div class="card">
        <h3 style="margin-bottom:0.8rem;">Teste de Resolução (dig @127.0.0.1)</h3>
        <form method="post" style="display:flex; gap:0.5rem;">
            {% csrf_token %}
            <input type="hidden" name="op" value="test_dig">
            <input type="text" name="fqdn" value="{{ tested_fqdn }}" style="flex:1;">
            <button type="submit" class="btn btn-secondary">Consultar</button>
        </form>
        {% if dig_result %}
            <div style="margin-top:0.8rem; background:#0f172a; color:#86efac; padding:0.7rem; border-radius:6px; font-family:monospace; font-size:0.84rem;">
                {{ tested_fqdn }} &rarr; {{ dig_result }}
            </div>
        {% endif %}
    </div>
</div>

<div class="card">
    <h3 style="margin-bottom:0.8rem;">Registros Ativos na Zona <code>empresa.test</code></h3>
    <table>
        <thead>
            <tr>
                <th>FQDN</th>
                <th>Tipo</th>
                <th>Destino</th>
                <th>PTR Reverso</th>
                <th>Autor</th>
                <th>Ação</th>
            </tr>
        </thead>
        <tbody>
            {% for r in records %}
            <tr>
                <td style="font-weight:600;">{{ r.hostname }}.empresa.test</td>
                <td><span class="pill pill-info">{{ r.record_type }}</span></td>
                <td><code>{{ r.target_value }}</code></td>
                <td>{% if r.create_ptr %}Sim{% else %}Não{% endif %}</td>
                <td>{{ r.created_by }}</td>
                <td>
                    {% if r.hostname != 'ns1' and r.hostname != 'console' %}
                    <form method="post" style="display:inline;">
                        {% csrf_token %}
                        <input type="hidden" name="op" value="delete">
                        <input type="hidden" name="record_id" value="{{ r.id }}">
                        <button type="submit" class="btn btn-danger btn-sm">Excluir</button>
                    </form>
                    {% else %}
                    <span style="font-size:0.78rem; color:#64748b;">Protegido</span>
                    {% endif %}
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% endblock %}
''')

write_file("dashboard/templates/dashboard/dhcp.html", '''
{% extends 'dashboard/base.html' %}
{% block content %}
<h2>DHCP Isolado — Kea DHCPv4 (Rede Interna 192.168.100.0/24)</h2>
<p style="color: #64748b; margin-bottom: 1.25rem;">Escutando exclusivamente na interface <code>enp0s8</code> · Pool dinâmico: <code>192.168.100.100 – 192.168.100.150</code> · DNS: <code>192.168.100.10</code> (sem gateway para preservar NAT).</p>

<div class="card">
    <h3 style="margin-bottom:0.8rem;">Cadastrar Reserva Estática por MAC Address</h3>
    <form method="post" style="display:grid; grid-template-columns: 1fr 1fr 1fr 1.2fr 140px; gap:0.6rem; align-items:end;">
        {% csrf_token %}
        <input type="hidden" name="op" value="save">
        <div>
            <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Hostname</label>
            <input type="text" name="hostname" placeholder="ex: ubuntu-cliente" required style="width:100%;">
        </div>
        <div>
            <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Endereço MAC</label>
            <input type="text" name="mac_address" placeholder="08:00:27:xx:xx:xx" required style="width:100%;">
        </div>
        <div>
            <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">IP Reservado</label>
            <input type="text" name="ip_address" placeholder="192.168.100.50" required style="width:100%;">
        </div>
        <div>
            <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Descrição</label>
            <input type="text" name="description" placeholder="Estação de testes" style="width:100%;">
        </div>
        <div>
            <button type="submit" class="btn btn-primary" style="width:100%;">Salvar Reserva</button>
        </div>
    </form>
</div>

<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1.25rem;">
    <div class="card">
        <h3 style="margin-bottom:0.8rem;">Reservas Estáticas Configuradas</h3>
        <table>
            <thead><tr><th>Hostname</th><th>MAC</th><th>IP Fixo</th><th>Ação</th></tr></thead>
            <tbody>
                {% for r in reservations %}
                <tr>
                    <td style="font-weight:600;">{{ r.hostname }}</td>
                    <td><code>{{ r.mac_address }}</code></td>
                    <td><code>{{ r.ip_address }}</code></td>
                    <td>
                        <form method="post" style="display:inline;">
                            {% csrf_token %}
                            <input type="hidden" name="op" value="delete">
                            <input type="hidden" name="reservation_id" value="{{ r.id }}">
                            <button type="submit" class="btn btn-danger btn-sm">Remover</button>
                        </form>
                    </td>
                </tr>
                {% empty %}
                <tr><td colspan="4" style="color:#64748b;">Nenhuma reserva estática cadastrada.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>

    <div class="card">
        <h3 style="margin-bottom:0.8rem;">Concessões Ativas (Leases Kea)</h3>
        <table>
            <thead><tr><th>IP Concedido</th><th>MAC</th><th>Hostname</th><th>Expira em</th></tr></thead>
            <tbody>
                {% for l in leases %}
                <tr>
                    <td><code>{{ l.address }}</code></td>
                    <td><code>{{ l.hwaddr }}</code></td>
                    <td>{{ l.hostname }}</td>
                    <td>{{ l.expire }}</td>
                </tr>
                {% empty %}
                <tr><td colspan="4" style="color:#64748b;">Nenhuma concessão ativa registrada no arquivo de leases.</td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</div>
{% endblock %}
''')

write_file("dashboard/templates/dashboard/samba.html", '''
{% extends 'dashboard/base.html' %}
{% block content %}
<h2>Serviço Exclusivo — Compartilhamento de Arquivos Samba / SMB</h2>
<p style="color: #64748b; margin-bottom: 1.25rem;">Servidor de arquivos autenticado na rede interna (<code>\\192.168.100.10</code>) com validação automática via <code>testparm -s</code>.</p>

<div style="display: grid; grid-template-columns: 1.3fr 1fr; gap: 1.25rem;">
    <div class="card">
        <h3 style="margin-bottom:0.8rem;">Criar ou Atualizar Compartilhamento SMB</h3>
        <form method="post" style="display:grid; grid-template-columns: 1fr 1.3fr 1fr; gap:0.6rem; align-items:end;">
            {% csrf_token %}
            <input type="hidden" name="op" value="save_share">
            <div>
                <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Nome do Share</label>
                <input type="text" name="name" placeholder="ex: projetos" required style="width:100%;">
            </div>
            <div>
                <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Descrição</label>
                <input type="text" name="comment" placeholder="Pasta da equipe" required style="width:100%;">
            </div>
            <div>
                <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Usuários Autorizados</label>
                <input type="text" name="valid_users" value="ronald" required style="width:100%;">
            </div>
            <div style="grid-column: span 2;">
                <label style="font-size:0.82rem;"><input type="checkbox" name="read_only"> Somente leitura (Read-Only)</label>
            </div>
            <div>
                <button type="submit" class="btn btn-primary" style="width:100%;">Publicar Share</button>
            </div>
        </form>
    </div>

    <div class="card">
        <h3 style="margin-bottom:0.8rem;">Credencial de Usuário SMB</h3>
        <form method="post" style="display:flex; gap:0.5rem; align-items:end;">
            {% csrf_token %}
            <input type="hidden" name="op" value="save_smb_user">
            <div style="flex:1;">
                <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Usuário Linux</label>
                <input type="text" name="smb_username" value="ronald" required style="width:100%;">
            </div>
            <div style="flex:1;">
                <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Senha SMB</label>
                <input type="password" name="smb_password" placeholder="••••" required style="width:100%;">
            </div>
            <button type="submit" class="btn btn-secondary">Definir</button>
        </form>
        <div style="margin-top:0.7rem; font-size:0.8rem; color:#475569;">
            Usuários habilitados no Samba:
            {% for u in smb_users %}<span class="pill pill-ok">{{ u.username }}</span> {% endfor %}
        </div>
    </div>
</div>

<div class="card">
    <h3 style="margin-bottom:0.8rem;">Compartilhamentos Publicados</h3>
    <table>
        <thead>
            <tr>
                <th>Compartilhamento</th>
                <th>Caminho Local</th>
                <th>Permissão</th>
                <th>Usuários Válidos</th>
                <th>Acesso Cliente</th>
                <th>Ação</th>
            </tr>
        </thead>
        <tbody>
            {% for sh in shares %}
            <tr>
                <td style="font-weight:600;">[{{ sh.name }}]</td>
                <td><code>{{ sh.path }}</code></td>
                <td>{% if sh.read_only %}<span class="pill pill-warn">Somente Leitura</span>{% else %}<span class="pill pill-ok">Leitura / Escrita</span>{% endif %}</td>
                <td>{{ sh.valid_users }}</td>
                <td><code>smb://192.168.100.10/{{ sh.name }}</code></td>
                <td>
                    {% if sh.name != 'departamentos' %}
                    <form method="post" style="display:inline;">
                        {% csrf_token %}
                        <input type="hidden" name="op" value="delete_share">
                        <input type="hidden" name="share_id" value="{{ sh.id }}">
                        <button type="submit" class="btn btn-danger btn-sm">Remover</button>
                    </form>
                    {% else %}
                    <span style="font-size:0.78rem; color:#64748b;">Base protegido</span>
                    {% endif %}
                </td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>

<div class="card">
    <h3 style="margin-bottom:0.5rem;">Sessões Ativas (<code>smbstatus -b</code>)</h3>
    <pre style="background:#0f172a; color:#e2e8f0; padding:0.85rem; border-radius:6px; font-size:0.8rem; overflow-x:auto;">{{ smb_status }}</pre>
</div>
{% endblock %}
''')

write_file("dashboard/templates/dashboard/vdi.html", '''
{% extends 'dashboard/base.html' %}
{% block content %}
<h2>Orquestrador de Máquinas Virtuais Remotas (VDI)</h2>
<p style="color: #64748b; margin-bottom: 1.25rem;">Provisionamento sob demanda no hipervisor VirtualBox do host físico via canal autenticado Host-Only (<code>192.168.56.1:8765</code>).</p>

{% if agent_online and inventory %}
<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-bottom: 1.25rem;">
    <div class="card" style="margin-bottom:0;">
        <div style="font-size:0.75rem; color:#64748b; font-weight:700;">STATUS DO AGENTE HOST</div>
        <div style="font-size:1.3rem; font-weight:700; color:#16a34a; margin-top:0.25rem;">● Conectado</div>
        <div style="font-size:0.76rem; color:#475569;">VirtualBox {{ inventory.virtualbox_version }}</div>
    </div>
    <div class="card" style="margin-bottom:0;">
        <div style="font-size:0.75rem; color:#64748b; font-weight:700;">RAM LIVRE NO HOST FÍSICO</div>
        <div style="font-size:1.3rem; font-weight:700; color:#0f172a; margin-top:0.25rem;">{{ inventory.host.ram_available_mb }} MB</div>
        <div style="font-size:0.76rem; color:#475569;">Total: {{ inventory.host.ram_total_mb }} MB ({{ inventory.host.ram_used_percent }}% uso)</div>
    </div>
    <div class="card" style="margin-bottom:0;">
        <div style="font-size:0.75rem; color:#64748b; font-weight:700;">CPU &amp; DISCO HOST</div>
        <div style="font-size:1.3rem; font-weight:700; color:#0f172a; margin-top:0.25rem;">{{ inventory.host.cpu_percent }} % CPU</div>
        <div style="font-size:0.76rem; color:#475569;">Livre: {{ inventory.host.disk_free_gb }} GB</div>
    </div>
    <div class="card" style="margin-bottom:0;">
        <div style="font-size:0.75rem; color:#64748b; font-weight:700;">IMAGEM-BASE VDI</div>
        <div style="font-size:1.2rem; font-weight:700; color:#15803d; margin-top:0.25rem;">{{ inventory.base_vm }}</div>
        <div style="font-size:0.76rem; color:#475569;">Próxima porta RDP: {{ next_rdp_port }}</div>
    </div>
</div>
{% else %}
<div class="alert alert-error">
    Agente VDI offline ou inacessível: {{ agent_error }}
</div>
{% endif %}

<div class="card">
    <h3 style="margin-bottom:0.8rem;">Provisionar Nova Instância VDI (Clone Headless + VRDE/RDP)</h3>
    <form method="post" style="display:grid; grid-template-columns: 1fr 1fr 1.3fr 180px; gap:0.65rem; align-items:end;">
        {% csrf_token %}
        <input type="hidden" name="op" value="provision">
        <div>
            <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Identificador (prefixo LAB-)</label>
            <input type="text" name="suffix" placeholder="ex: ALUNO-01" required style="width:100%;">
        </div>
        <div>
            <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Proprietário</label>
            <input type="text" name="owner" value="{{ username }}" required style="width:100%;">
        </div>
        <div>
            <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Perfil de Hardware</label>
            <select name="profile" style="width:100%;">
                <option value="perfil-leve">perfil-leve (1 vCPU / 1 GiB RAM)</option>
                <option value="perfil-padrao">perfil-padrao (2 vCPUs / 1.5 GiB RAM)</option>
            </select>
        </div>
        <div>
            <button type="submit" class="btn btn-primary" style="width:100%;">🚀 Criar &amp; Iniciar VDI</button>
        </div>
    </form>
</div>

<div class="card">
    <h3 style="margin-bottom:0.8rem;">Instâncias VDI Provisionadas</h3>
    <table>
        <thead>
            <tr>
                <th>Instância</th>
                <th>Proprietário</th>
                <th>Perfil</th>
                <th>Acesso RDP (VRDE)</th>
                <th>Estado</th>
                <th>Ações</th>
            </tr>
        </thead>
        <tbody>
            {% for vm in instances %}
            <tr>
                <td style="font-weight:700;">{{ vm.instance_name }}</td>
                <td>{{ vm.owner }}</td>
                <td><span class="pill pill-info">{{ vm.profile }}</span></td>
                <td><code>192.168.56.1:{{ vm.rdp_port }}</code></td>
                <td>
                    {% if vm.status == 'RUNNING' %}
                        <span class="pill pill-ok">● RUNNING</span>
                    {% else %}
                        <span class="pill pill-warn">● {{ vm.status }}</span>
                    {% endif %}
                </td>
                <td style="display:flex; gap:0.4rem; flex-wrap:wrap;">
                    <form method="post" style="display:inline;">
                        {% csrf_token %}
                        <input type="hidden" name="op" value="stop">
                        <input type="hidden" name="instance_name" value="{{ vm.instance_name }}">
                        <button type="submit" class="btn btn-warning btn-sm">Desligar (ACPI)</button>
                    </form>
                    <form method="post" style="display:inline;">
                        {% csrf_token %}
                        <input type="hidden" name="op" value="stop">
                        <input type="hidden" name="instance_name" value="{{ vm.instance_name }}">
                        <input type="hidden" name="force" value="1">
                        <button type="submit" class="btn btn-secondary btn-sm">Forçar Off</button>
                    </form>
                    <form method="post" style="display:inline;">
                        {% csrf_token %}
                        <input type="hidden" name="op" value="delete">
                        <input type="hidden" name="instance_name" value="{{ vm.instance_name }}">
                        <button type="submit" class="btn btn-danger btn-sm">Excluir</button>
                    </form>
                </td>
            </tr>
            {% empty %}
            <tr><td colspan="6" style="color:#64748b;">Nenhuma instância VDI provisionada ainda.</td></tr>
            {% endfor %}
        </tbody>
    </table>
</div>

{% if remote_vms %}
<div class="card">
    <h3 style="margin-bottom:0.8rem;">Inventário Completo do Hipervisor Host</h3>
    <table>
        <thead><tr><th>Nome no VirtualBox</th><th>UUID</th><th>Proteção</th><th>Estado</th></tr></thead>
        <tbody>
            {% for rv in remote_vms %}
            <tr>
                <td style="font-weight:600;">{{ rv.name }}</td>
                <td><code>{{ rv.uuid }}</code></td>
                <td>{% if rv.protected %}<span class="pill pill-warn">Infraestrutura Protegida</span>{% else %}<span class="pill pill-info">Dinâmica VDI</span>{% endif %}</td>
                <td>{% if rv.running %}<span class="pill pill-ok">Em Execução</span>{% else %}<span class="pill pill-err">Desligada</span>{% endif %}</td>
            </tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% endif %}
{% endblock %}
''')

write_file("dashboard/templates/dashboard/auditoria.html", '''
{% extends 'dashboard/base.html' %}
{% block content %}
<h2>Trilha de Auditoria e Governança Operacional</h2>
<p style="color: #64748b; margin-bottom: 1.25rem;">Registro persistente de autenticações, alterações de infraestrutura, operações VDI e tentativas bloqueadas por RBAC.</p>

<div class="card">
    <form method="get" style="display:flex; gap:0.7rem; align-items:end; flex-wrap:wrap;">
        <div>
            <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Módulo</label>
            <select name="module">
                <option value="">Todos os módulos</option>
                {% for m in modules %}
                    <option value="{{ m }}" {% if mod_filter == m %}selected{% endif %}>{{ m }}</option>
                {% endfor %}
            </select>
        </div>
        <div>
            <label style="font-size:0.78rem; font-weight:600; display:block; margin-bottom:4px;">Resultado</label>
            <select name="status">
                <option value="">Todos</option>
                <option value="SUCESSO" {% if status_filter == 'SUCESSO' %}selected{% endif %}>SUCESSO</option>
                <option value="NEGADO" {% if status_filter == 'NEGADO' %}selected{% endif %}>NEGADO (RBAC/Auth)</option>
                <option value="ERRO" {% if status_filter == 'ERRO' %}selected{% endif %}>ERRO</option>
            </select>
        </div>
        <button type="submit" class="btn btn-primary">Filtrar</button>
        <a href="/auditoria/" class="btn btn-secondary">Limpar</a>
    </form>
</div>

<div class="card">
    <table>
        <thead>
            <tr>
                <th>Data / Hora</th>
                <th>Usuário (Perfil)</th>
                <th>IP Origem</th>
                <th>Módulo</th>
                <th>Ação</th>
                <th>Alvo</th>
                <th>Status</th>
                <th>Detalhes</th>
            </tr>
        </thead>
        <tbody>
            {% for log in logs %}
            <tr>
                <td style="white-space:nowrap;">{{ log.timestamp|date:"d/m/Y H:i:s" }}</td>
                <td><strong>{{ log.username }}</strong><br><span style="font-size:0.75rem; color:#64748b;">{{ log.role }}</span></td>
                <td><code>{{ log.source_ip }}</code></td>
                <td><span class="pill pill-info">{{ log.module }}</span></td>
                <td style="font-weight:600;">{{ log.action }}</td>
                <td><code>{{ log.target }}</code></td>
                <td>
                    {% if log.status == 'SUCESSO' %}<span class="pill pill-ok">SUCESSO</span>
                    {% elif log.status == 'NEGADO' %}<span class="pill pill-warn">NEGADO</span>
                    {% else %}<span class="pill pill-err">{{ log.status }}</span>{% endif %}
                </td>
                <td style="font-size:0.8rem; color:#475569;">{{ log.details }}</td>
            </tr>
            {% empty %}
            <tr><td colspan="8" style="color:#64748b;">Nenhum evento registrado para o filtro selecionado.</td></tr>
            {% endfor %}
        </tbody>
    </table>
</div>
{% endblock %}
''')
print("\nTodos os arquivos da Parte 2 foram gerados com sucesso!")
