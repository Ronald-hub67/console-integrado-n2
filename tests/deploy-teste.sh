#!/bin/bash
# T-DEP: implantacao reproduzivel a partir do repositorio, em diretorio temporario.
# Nao toca a producao (/opt/console_n2); usa venv e banco novos e a porta 127.0.0.1:8099.
# No Windows:  git archive --format=tar.gz -o n2-head.tgz HEAD backend infra
#              scp n2-head.tgz tests/deploy-teste.sh ronald@192.168.56.10:~/
# No servidor: bash ~/deploy-teste.sh ~/n2-head.tgz
set -e
PKG="${1:-$HOME/n2-head.tgz}"
D=$HOME/n2-dep-teste; rm -rf "$D"; mkdir -p "$D"; cd "$D"
tar xzf "$PKG"
echo "== arquivos extraidos: $(find backend -type f | wc -l) (backend)"
python3 -m venv venv
T0=$(date +%s)
venv/bin/pip install -q --disable-pip-version-check -r backend/requirements.txt
echo "== pip install -r requirements.txt: OK em $(( $(date +%s)-T0 ))s"
echo "== diferencas de dependencias (venv novo x venv de producao):"
diff <(venv/bin/pip freeze | sort) <(/opt/console_n2/venv/bin/pip freeze | sort) && echo "nenhuma"
cd backend
# Chave descartavel, so para este teste (nunca a do .env de producao)
export DJANGO_SECRET_KEY=$(../venv/bin/python -c "import secrets;print(secrets.token_urlsafe(50))") DJANGO_DEBUG=False DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
../venv/bin/python manage.py check 2>&1 | tail -1
../venv/bin/python manage.py migrate --noinput 2>&1 | tail -3
../venv/bin/python manage.py test dashboard 2>&1 | grep -E "^Ran|^OK|FAILED"
../venv/bin/python manage.py runserver 127.0.0.1:8099 --noreload >/dev/null 2>&1 & P=$!
sleep 4
../venv/bin/python - <<'PY'
import urllib.request, urllib.error
class N(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
o = urllib.request.build_opener(N)
for p in ["/login/", "/", "/dns/", "/vdi/", "/samba/", "/nao-existe/"]:
    try: r = o.open("http://127.0.0.1:8099" + p); print("GET", p, r.status)
    except urllib.error.HTTPError as e: print("GET", p, e.code, e.headers.get("Location") or "")
PY
kill $P; wait $P 2>/dev/null || true
echo "== hash backend teste x /opt/console_n2:"
n=0; d=0
for f in $(find . -type f -not -path "./db.sqlite3" -not -path "*/__pycache__/*"); do
    n=$((n+1)); cmp -s "$f" "/opt/console_n2/$f" || { d=$((d+1)); echo "DIFERENTE $f"; }
done
echo "$n arquivos comparados, $d diferentes"
echo "== producao intacta: console-n2 $(systemctl is-active console-n2), apache2 $(systemctl is-active apache2)"
cd ~; rm -rf "$D"; echo "== diretorio temporario removido"
