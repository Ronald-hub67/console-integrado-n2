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
    remote = request.META.get("REMOTE_ADDR", "127.0.0.1")
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    # So confia no X-Forwarded-For quando a requisicao veio do proxy local (Apache).
    # O Apache acrescenta o IP real do cliente no FIM da lista; valores anteriores
    # podem ter sido enviados pelo proprio cliente e nao sao confiaveis.
    if xff and remote in {"127.0.0.1", "::1"}:
        return xff.split(",")[-1].strip()
    return remote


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
    {"id": "apache2", "name": "Apache (HTTP/HTTPS)", "port": "80 / 443", "service_name": "apache2", "category": "Parte 1"},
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
            f.write(f"recover requested at {datetime.now().isoformat()}\n")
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


SERIAL_RE = re.compile(r"(\d{10})\s*;\s*Serial")


def next_dns_serial(*zone_contents: str) -> int:
    """Serial no formato AAAAMMDDNN, sempre maior que o publicado.

    Toda publicacao (inclusao, alteracao ou exclusao de registro) gera um
    serial novo, mesmo com varias alteracoes no mesmo dia ou na mesma hora.
    """
    base = int(datetime.now().strftime("%Y%m%d") + "00")
    current = 0
    for content in zone_contents:
        match = SERIAL_RE.search(content or "")
        if match:
            current = max(current, int(match.group(1)))
    return max(base, current + 1)


def apply_bind9_configuration():
    ensure_default_dns_records()
    records = list(DnsRecord.objects.all().order_by("hostname"))

    fwd_path = "/etc/bind/zones/db.empresa.test"
    rev_path = "/etc/bind/zones/db.192.168.100"

    old_fwd = open(fwd_path, "r", encoding="utf-8").read() if os.path.exists(fwd_path) else ""
    old_rev = open(rev_path, "r", encoding="utf-8").read() if os.path.exists(rev_path) else ""

    old_match = SERIAL_RE.search(old_fwd)
    old_serial = old_match.group(1) if old_match else "nenhum"
    serial = next_dns_serial(old_fwd, old_rev)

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

    try:
        # Backup da versao publicada antes de sobrescrever (rollback manual)
        if old_fwd:
            _write_root_file(fwd_path + ".bak", old_fwd)
        if old_rev:
            _write_root_file(rev_path + ".bak", old_rev)

        _write_root_file(fwd_path, "\n".join(forward_lines) + "\n")
        _write_root_file(rev_path, "\n".join(reverse_lines) + "\n")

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

        return True, f"Zonas DNS validadas e recarregadas (Serial {old_serial} -> {serial})."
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
    new_json = json.dumps(kea_config, indent=2) + "\n"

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


SAMBA_SHARE_RE = re.compile(r"^[a-z0-9_-]{1,32}$")
SAMBA_USER_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
SAMBA_COTA_HELPER = "/usr/local/sbin/n2-samba-cota"
SAMBA_QUOTA_MIN_MB = 16
SAMBA_QUOTA_MAX_MB = 4096


def clean_samba_comment(comment: str) -> str:
    """Descricao segura para o smb.conf: sem quebra de linha nem caracteres de controle.

    Um '\\n' no comentario permitiria injetar diretivas (ex.: 'root preexec')
    no smb.conf, que roda como root.
    """
    cleaned = re.sub(r"[^\w .,()/-]", "", comment or "", flags=re.UNICODE)
    return re.sub(r" {2,}", " ", cleaned).strip()[:80] or "Compartilhamento Interno"


def parse_samba_users(raw: str, require_existing: bool = True):
    """Lista de usuarios separada por virgula/espaco. Retorna (lista, erro)."""
    import pwd

    users = [u for u in re.split(r"[,\s]+", (raw or "").strip().lower()) if u]
    for u in users:
        if not SAMBA_USER_RE.match(u):
            return [], f"Usuário inválido: '{u}'. Use letras minúsculas, números, _ ou -."
        if require_existing:
            try:
                pwd.getpwnam(u)
            except KeyError:
                return [], f"Usuário '{u}' não existe no servidor Linux."
    # remove duplicados preservando a ordem
    return list(dict.fromkeys(users)), ""


def _samba_share_is_safe(sh) -> bool:
    users, err = parse_samba_users(sh.valid_users, require_existing=False)
    wl, err2 = parse_samba_users(sh.write_list, require_existing=False)
    return bool(SAMBA_SHARE_RE.match(sh.name)) and bool(users) and not err and not err2 \
        and sh.path == f"/srv/samba/{sh.name}"


def apply_samba_quota(name: str, quota_mb: int):
    """Cria ou amplia a cota rigida (imagem ext4 em loop) via helper root."""
    if not os.path.exists(SAMBA_COTA_HELPER):
        return False, "Helper de cotas não instalado (infra/scripts/n2-root-setup.sh)."
    res = subprocess.run(
        ["sudo", "-n", SAMBA_COTA_HELPER, "aplicar", name, str(int(quota_mb))],
        capture_output=True, text=True, timeout=120,
    )
    if res.returncode != 0:
        return False, (res.stderr or res.stdout or "falha no helper de cotas").strip()
    return True, res.stdout.strip()


def remove_samba_quota(name: str):
    if not os.path.exists(SAMBA_COTA_HELPER) or not SAMBA_SHARE_RE.match(name):
        return False, "helper ausente ou nome inválido"
    res = subprocess.run(["sudo", "-n", SAMBA_COTA_HELPER, "remover", name], capture_output=True, text=True, timeout=60)
    return res.returncode == 0, (res.stdout or res.stderr).strip()


def get_share_usage(path: str):
    """Uso da cota em MB (so quando o compartilhamento e um ponto de montagem com cota)."""
    import shutil

    if not os.path.ismount(path):
        return None
    du = shutil.disk_usage(path)
    mb = 1024 * 1024
    total = du.total // mb
    used = du.used // mb
    return {"total_mb": total, "used_mb": used, "free_mb": du.free // mb,
            "percent": round(100 * used / total) if total else 0}


def apply_samba_configuration():
    ensure_default_samba_shares()
    shares = [sh for sh in SambaShare.objects.all().order_by("name") if _samba_share_is_safe(sh)]

    lines = [
        "[global]",
        "   workgroup = EMPRESA",
        "   server string = Servidor de Arquivos N2 - Campus Acopiara",
        "   server role = standalone server",
        # Rede interna (clientes do laboratorio) + host-only (Windows do aluno como cliente real)
        "   interfaces = 127.0.0.0/8 192.168.100.10/24 192.168.56.10/24",
        "   bind interfaces only = yes",
        "   hosts allow = 127. 192.168.100. 192.168.56.",
        "   hosts deny = ALL",
        "   security = user",
        "   map to guest = Never",
        "   server min protocol = SMB2_10",
        "   log file = /var/log/samba/log.%m",
        "   max log size = 1000",
        "",
    ]

    for sh in shares:
        subprocess.run(["sudo", "/usr/bin/mkdir", "-p", sh.path], check=False, timeout=5)
        if sh.quota_mb:
            ok, msg = apply_samba_quota(sh.name, sh.quota_mb)
            if not ok:
                return False, f"Cota de [{sh.name}] não aplicada: {msg}"
        subprocess.run(["sudo", "/usr/bin/chown", "-R", "ronald:ronald", sh.path], check=False, timeout=5)
        subprocess.run(["sudo", "/usr/bin/chmod", "-R", "0775", sh.path], check=False, timeout=5)

        valid_users, _ = parse_samba_users(sh.valid_users, require_existing=False)
        write_list, _ = parse_samba_users(sh.write_list, require_existing=False)
        lines.extend([
            f"[{sh.name}]",
            f"   comment = {clean_samba_comment(sh.comment)}",
            f"   path = {sh.path}",
            f"   browseable = {'yes' if sh.browseable else 'no'}",
            f"   read only = {'yes' if sh.read_only else 'no'}",
            f"   valid users = {' '.join(valid_users)}",
        ])
        if write_list:
            lines.append(f"   write list = {' '.join(write_list)}")
        lines.extend([
            # Acesso no disco sempre como 'ronald'; quem pode o que e decidido pelo Samba acima
            "   force user = ronald",
            "   force group = ronald",
            "   create mask = 0664",
            "   directory mask = 0775",
            "",
        ])

    smb_path = "/etc/samba/smb.conf"
    old_smb = open(smb_path, "r", encoding="utf-8").read() if os.path.exists(smb_path) else ""

    try:
        _write_root_file(smb_path, "\n".join(lines))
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
            input=f"{password}\n{password}\n",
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
