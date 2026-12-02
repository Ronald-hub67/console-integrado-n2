import os
import psutil
import time
import subprocess
import urllib.request

def get_system_metrics():
    cpu = psutil.cpu_percent(interval=None)
    mem = psutil.virtual_memory()
    disk_path = '/srv/portal/arquivos' if os.path.exists('/srv/portal/arquivos') else '/'
    disk = psutil.disk_usage(disk_path)
    boot = psutil.boot_time()
    uptime_h = round((time.time() - boot) / 3600, 1)
    return {
        'cpu': cpu,
        'ram_used': round(mem.used / (1024**3), 1),
        'ram_total': round(mem.total / (1024**3), 1),
        'ram_percent': mem.percent,
        'disk_used': round(disk.used / (1024**3), 1),
        'disk_total': round(disk.total / (1024**3), 1),
        'disk_percent': disk.percent,
        'uptime_h': uptime_h
    }

def check_service_status(name):
    try:
        res = subprocess.run(['systemctl', 'is-active', name], capture_output=True, text=True, timeout=2)
        st = res.stdout.strip()
        if st == 'active':
            return 'Ativo'
        elif st == 'inactive':
            return 'Inativo'
        else:
            return 'Falha'
    except Exception:
        return 'Desconhecido'

def get_all_services_status():
    svcs = [
        {'id': 'apache2', 'name': 'Apache (HTTP)', 'port': 80, 'service_name': 'apache2'},
        {'id': 'vsftpd', 'name': 'vsftpd (FTP)', 'port': 21, 'service_name': 'vsftpd'},
        {'id': 'postfix', 'name': 'Postfix (SMTP)', 'port': 25, 'service_name': 'postfix'},
        {'id': 'dovecot', 'name': 'Dovecot (IMAP)', 'port': 143, 'service_name': 'dovecot'},
        {'id': 'ssh', 'name': 'OpenSSH (SSH)', 'port': 22, 'service_name': 'ssh'},
    ]
    for s in svcs:
        s['status'] = check_service_status(s['service_name'])
    return svcs

def test_http_latency():
    start = time.time()
    try:
        req = urllib.request.Request('http://127.0.0.1/', headers={'User-Agent': 'N2-Monitor'})
        with urllib.request.urlopen(req, timeout=3) as resp:
            return {'status_code': resp.status, 'time_ms': int((time.time() - start) * 1000), 'ok': True}
    except Exception:
        return {'status_code': 0, 'time_ms': int((time.time() - start) * 1000), 'ok': False}
