#!/bin/bash
# Projeto N2 - ajustes que exigem root, executados uma unica vez:
#   B. permissoes 0440 em /etc/sudoers.d/{hostnamectl,journalctl_logs,tail_logs}
#   S. Samba: helper de cotas (/usr/local/sbin/n2-samba-cota) e usuarios n2smb_rw/n2smb_ro
#   D. HTTPS no Apache (443) com certificado autoassinado + Django so em 127.0.0.1
# Uso (no servidor):  sudo bash ~/n2-deploy/n2-root-setup.sh
# Nao contem segredos: a chave privada e gerada aqui e fica em /etc/ssl/private.
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
TS="$(date +%Y%m%d%H%M%S)"
KEY=/etc/ssl/private/console-n2.key
CRT=/etc/ssl/certs/console-n2.crt
DROPIN_DIR=/etc/systemd/system/console-n2.service.d

echo "== B. Permissoes do sudoers"
for f in hostnamectl journalctl_logs tail_logs; do
    if [ -f "/etc/sudoers.d/$f" ]; then
        chown root:root "/etc/sudoers.d/$f"
        chmod 0440 "/etc/sudoers.d/$f"
    fi
done
ls -l /etc/sudoers.d/
visudo -c

echo "== S. Samba: helper de cotas e usuarios tecnicos de teste"
install -o root -g root -m 0755 "$SRC/n2-samba-cota" /usr/local/sbin/n2-samba-cota
SUDO_COTA=/etc/sudoers.d/console_n2_samba_cota
TMP_SUDO="$(mktemp)"
echo "ronald ALL=(root) NOPASSWD: /usr/local/sbin/n2-samba-cota" > "$TMP_SUDO"
visudo -cf "$TMP_SUDO"
install -o root -g root -m 0440 "$TMP_SUDO" "$SUDO_COTA"
rm -f "$TMP_SUDO"
for u in n2smb_rw n2smb_ro; do
    id "$u" >/dev/null 2>&1 || useradd --system -M -N -s /usr/sbin/nologin -c "Usuario SMB de teste N2" "$u"
done
id n2smb_rw; id n2smb_ro
visudo -c

echo "== D1. Certificado autoassinado"
if [ ! -f "$KEY" ] || [ ! -f "$CRT" ]; then
    openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
        -keyout "$KEY" -out "$CRT" \
        -subj "/C=BR/O=Projeto N2/CN=console.empresa.test" \
        -addext "subjectAltName=DNS:console.empresa.test,IP:192.168.56.10,IP:192.168.100.10"
fi
chown root:root "$KEY" "$CRT"
chmod 0600 "$KEY"
chmod 0644 "$CRT"
openssl x509 -in "$CRT" -noout -subject -enddate -ext subjectAltName -fingerprint -sha256

echo "== D2. Apache (ssl, proxy, headers) e vhost"
a2enmod -q ssl proxy proxy_http headers
install -o root -g root -m 0644 "$SRC/console-n2-ssl.conf" /etc/apache2/sites-available/console-n2-ssl.conf
a2ensite -q console-n2-ssl
if ! apache2ctl configtest; then
    echo "configtest falhou: desfazendo o vhost novo"
    a2dissite -q console-n2-ssl
    exit 1
fi
systemctl restart apache2

echo "== D3. Django so em 127.0.0.1:8000"
mkdir -p "$DROPIN_DIR"
[ -f "$DROPIN_DIR/localhost.conf" ] && cp -p "$DROPIN_DIR/localhost.conf" "$DROPIN_DIR/localhost.conf.bak-$TS"
install -o root -g root -m 0644 "$SRC/localhost.conf" "$DROPIN_DIR/localhost.conf"
systemctl daemon-reload
systemctl restart console-n2.service
sleep 3

echo "== Verificacao"
systemctl is-active apache2 console-n2.service
ss -ltn | grep -E ':(80|443|8000) '
python3 - <<'PY' || true
import ssl, urllib.request
ctx = ssl._create_unverified_context()  # certificado autoassinado
r = urllib.request.urlopen("https://127.0.0.1/login/", context=ctx, timeout=10)
print("https://127.0.0.1/login/ -> HTTP", r.status)
PY
echo "OK - ajustes concluidos"
