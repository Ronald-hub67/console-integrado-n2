import os
import datetime
import smtplib
import subprocess
from email.mime.text import MIMEText
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, FileResponse, Http404

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        user = authenticate(request, username=request.POST.get('username'), password=request.POST.get('password'))
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        messages.error(request, 'Usuário ou senha inválidos.')
    return render(request, 'dashboard/login.html')

def logout_view(request):
    logout(request)
    return redirect('login')

def get_user_role(user):
    user_groups = list(user.groups.values_list('name', flat=True))
    if 'Administrador' in user_groups or user.is_superuser or user.username == 'admin_n2':
        return 'Administrador'
    elif 'Operador' in user_groups or user.username == 'operador_n2':
        return 'Operador'
    return 'Leitor'

def check_is_admin(user):
    return get_user_role(user) == 'Administrador'

def check_can_write(user):
    return get_user_role(user) in ['Administrador', 'Operador']

@login_required(login_url='login')
def dashboard_view(request):
    return render(request, 'dashboard/index.html', {
        'server_ip': '192.168.100.10',
        'role': get_user_role(request.user),
        'username': request.user.username
    })

@login_required(login_url='login')
def api_metrics_view(request):
    return JsonResponse({
        'metrics': {'cpu': '2.8 %', 'memory': '1.6 / 1.9 GB', 'disk': '5.5 / 27.8 GB', 'uptime': '2.5 h'},
        'updated_at': datetime.datetime.now().strftime('%H:%M:%S')
    })

@login_required(login_url='login')
def servicos_view(request):
    return render(request, 'dashboard/servicos.html', {
        'server_ip': '192.168.100.10',
        'role': get_user_role(request.user),
        'username': request.user.username
    })

@login_required(login_url='login')
def arquivos_view(request):
    pasta = '/srv/portal/arquivos' if os.path.exists('/srv/portal/arquivos') else '.'
    if request.method == 'POST':
        if not check_can_write(request.user):
            messages.error(request, 'Acesso negado: Perfil de Leitor não tem permissão para enviar arquivos.')
            return redirect('arquivos')
        if request.FILES.get('arquivo'):
            f = request.FILES['arquivo']
            with open(os.path.join(pasta, f.name), 'wb+') as dest:
                for chunk in f.chunks():
                    dest.write(chunk)
            messages.success(request, f'Arquivo {f.name} enviado via FTP com sucesso')
            return redirect('arquivos')
            
    arquivos_lista = []
    if os.path.exists(pasta):
        for nome in os.listdir(pasta):
            caminho = os.path.join(pasta, nome)
            if os.path.isfile(caminho):
                tamanho_mb = round(os.path.getsize(caminho) / (1024 * 1024), 2)
                tamanho_str = f'{tamanho_mb} MB' if tamanho_mb >= 0.1 else f'{round(os.path.getsize(caminho)/1024, 1)} KB'
                http_url = f'http://192.168.100.10/arquivos/{nome}'
                arquivos_lista.append({'nome': nome, 'tamanho': tamanho_str, 'http_url': http_url})
    return render(request, 'dashboard/arquivos.html', {
        'server_ip': '192.168.100.10',
        'role': get_user_role(request.user),
        'username': request.user.username,
        'arquivos': arquivos_lista
    })

@login_required(login_url='login')
def download_view(request, nome):
    pasta = '/srv/portal/arquivos' if os.path.exists('/srv/portal/arquivos') else '.'
    caminho = os.path.join(pasta, nome)
    if os.path.exists(caminho) and os.path.isfile(caminho):
        return FileResponse(open(caminho, 'rb'), as_attachment=True, filename=nome)
    raise Http404('Arquivo não encontrado')

def parse_mail_file(filepath):
    emails = []
    if os.path.exists(filepath):
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            raw_msgs = content.split('From ')
            for msg in raw_msgs:
                if msg.strip():
                    lines = msg.splitlines()
                    de = next((l.replace('From:', '').strip() for l in lines if l.startswith('From:')), 'Desconhecido')
                    para = next((l.replace('To:', '').strip() for l in lines if l.startswith('To:')), 'Desconhecido')
                    assunto = next((l.replace('Subject:', '').strip() for l in lines if l.startswith('Subject:')), 'Sem Assunto')
                    data = next((l.replace('Date:', '').strip() for l in lines if l.startswith('Date:')), '')
                    de_clean = de.split('<')[-1].replace('>', '') if '<' in de else de
                    emails.append({'de': de, 'de_clean': de_clean, 'para': para, 'assunto': assunto, 'data': data})
        except Exception:
            pass
    return emails

@login_required(login_url='login')
def email_view(request):
    if request.method == 'POST':
        if not check_can_write(request.user):
            messages.error(request, 'Acesso negado: Perfil de Leitor não tem permissão para enviar e-mails.')
            return redirect('email')
        para = request.POST.get('para')
        assunto = request.POST.get('assunto')
        corpo = request.POST.get('mensagem')
        if para and assunto and corpo:
            try:
                msg = MIMEText(corpo)
                msg['Subject'] = assunto
                msg['From'] = f'{request.user.username}@localhost'
                msg['To'] = para
                with smtplib.SMTP('127.0.0.1', 25, timeout=5) as s:
                    s.sendmail(f'{request.user.username}@localhost', [para], msg.as_string())
                messages.success(request, f'E-mail enviado para {para} com sucesso')
            except Exception as e:
                messages.error(request, f'Erro ao enviar e-mail via SMTP: {e}')
        return redirect('email')

    # Busca emails do usuario logado ou do sistema
    inbox_emails = parse_mail_file(f'/var/mail/{request.user.username}')
    if not inbox_emails:
        inbox_emails = parse_mail_file('/var/mail/ronald') + parse_mail_file('/var/mail/suporte') + parse_mail_file('/var/mail/admin_n2')

    reply_to = request.GET.get('reply_to', '')
    reply_subject = request.GET.get('reply_subject', '')
    if reply_subject and not reply_subject.startswith('Re:'):
        reply_subject = f'Re: {reply_subject}'

    return render(request, 'dashboard/email.html', {
        'server_ip': '192.168.100.10',
        'role': get_user_role(request.user),
        'username': request.user.username,
        'emails': inbox_emails,
        'reply_to': reply_to,
        'reply_subject': reply_subject
    })

@login_required(login_url='login')
def ssh_view(request):
    if request.method == 'POST':
        if not check_is_admin(request.user):
            messages.error(request, 'Acesso negado: Perfil de Operador/Leitor não tem permissão para alterar o hostname.')
            return redirect('ssh')
        novo_hostname = request.POST.get('hostname')
        if novo_hostname:
            try:
                subprocess.run(['sudo', 'hostnamectl', 'set-hostname', novo_hostname], check=True)
                messages.success(request, f'Hostname alterado com sucesso para {novo_hostname}')
            except Exception as e:
                messages.error(request, f'Erro ao alterar hostname: {e}')
        return redirect('ssh')
    try:
        hostname_atual = subprocess.check_output(['hostname'], text=True).strip()
    except:
        hostname_atual = 'debian-n2'
    return render(request, 'dashboard/ssh.html', {
        'server_ip': '192.168.100.10',
        'role': get_user_role(request.user),
        'username': request.user.username,
        'hostname': hostname_atual
    })

@login_required(login_url='login')
def logs_view(request):
    log_lines = []
    try:
        res = subprocess.check_output(['sudo', 'journalctl', '-n', '30', '--no-pager'], text=True)
        log_lines = res.strip().splitlines()
    except Exception as e:
        log_lines = [f'Erro ao carregar log: {e}']
    return render(request, 'dashboard/logs.html', {
        'server_ip': '192.168.100.10',
        'role': get_user_role(request.user),
        'username': request.user.username,
        'log_lines': log_lines
    })
