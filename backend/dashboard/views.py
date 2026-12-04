import datetime
import ipaddress
import os
import re
import smtplib
import subprocess
from email.mime.text import MIMEText

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import redirect, render

from .models import AuditLog, DhcpReservation, DnsRecord, SambaShare, VdiInstance
from .services import (
    SAMBA_QUOTA_MAX_MB,
    SAMBA_QUOTA_MIN_MB,
    SAMBA_SHARE_RE,
    clean_samba_comment,
    get_share_usage,
    parse_samba_users,
    remove_samba_quota,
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


# RAM exigida por perfil (igual a ALLOWED_PROFILES do host-agent).
VDI_PROFILE_RAM_MB = {"perfil-leve": 1024, "perfil-padrao": 1536}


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

            # Banco e zonas andam juntos: se a publicacao falhar, desfaz o registro
            with transaction.atomic():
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
                if not ok:
                    transaction.set_rollback(True)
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
                with transaction.atomic():
                    rec.delete()
                    ok, msg = apply_bind9_configuration()
                    if not ok:
                        transaction.set_rollback(True)
                log_audit(request, "DNS", "DELETE_RECORD", target=fqdn, status="SUCESSO" if ok else "ERRO", details=msg)
                if ok:
                    messages.success(request, f"Registro {fqdn} removido. {msg}")
                else:
                    messages.error(request, f"Erro ao recarregar BIND 9 (registro mantido, zonas restauradas): {msg}")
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

            # T-DHCP-02: valida conflitos ANTES de gravar e ANTES de tocar no Kea.
            alvo = f"{hostname} ({mac_raw} -> {ip_str})"
            conflito_ip = DhcpReservation.objects.filter(ip_address=ip_str).exclude(mac_address=mac_raw).first()
            conflito_mac = DhcpReservation.objects.filter(mac_address=mac_raw).exclude(ip_address=ip_str).first()
            if conflito_ip or conflito_mac:
                if conflito_ip:
                    motivo = f"IP {ip_str} já está reservado para {conflito_ip.hostname} ({conflito_ip.mac_address})."
                else:
                    motivo = f"MAC {mac_raw} já possui reserva para {conflito_mac.ip_address} ({conflito_mac.hostname}). Exclua a reserva antiga antes."
                log_audit(request, "DHCP", "UPSERT_RESERVATION", target=alvo, status="NEGADO", details=f"Conflito: {motivo} Kea não foi alterado.")
                messages.error(request, f"Reserva recusada: {motivo}")
                return redirect("dhcp")

            try:
                with transaction.atomic():
                    DhcpReservation.objects.update_or_create(
                        mac_address=mac_raw,
                        defaults={
                            "hostname": hostname,
                            "ip_address": ip_str,
                            "description": desc,
                            "created_by": request.user.username,
                        },
                    )
            except IntegrityError:
                log_audit(request, "DHCP", "UPSERT_RESERVATION", target=alvo, status="NEGADO", details="Conflito de IP/MAC detectado pelo banco. Kea não foi alterado.")
                messages.error(request, "Reserva recusada: IP ou MAC já utilizado por outra reserva.")
                return redirect("dhcp")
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
            raw_name = request.POST.get("name", "").strip().lower()
            comment = clean_samba_comment(request.POST.get("comment", ""))
            read_only = request.POST.get("read_only") == "on"
            alvo = f"\\\\192.168.100.10\\{raw_name}"

            erro = ""
            valid_users, err_users = parse_samba_users(request.POST.get("valid_users", "ronald"))
            write_list, err_wl = parse_samba_users(request.POST.get("write_list", ""))
            try:
                quota_mb = int(request.POST.get("quota_mb") or 0)
            except ValueError:
                quota_mb = -1
            atual = SambaShare.objects.filter(name=raw_name).first()

            if not SAMBA_SHARE_RE.match(raw_name):
                erro = "Nome de compartilhamento inválido (1 a 32 caracteres: a-z, 0-9, _ ou -)."
            elif err_users or not valid_users:
                erro = err_users or "Informe ao menos um usuário autorizado."
            elif err_wl:
                erro = err_wl
            elif set(write_list) - set(valid_users):
                erro = "Usuários com escrita precisam estar também entre os autorizados."
            elif quota_mb != 0 and not (SAMBA_QUOTA_MIN_MB <= quota_mb <= SAMBA_QUOTA_MAX_MB):
                erro = f"Cota deve ser 0 (sem cota) ou entre {SAMBA_QUOTA_MIN_MB} e {SAMBA_QUOTA_MAX_MB} MB."
            elif atual and atual.quota_mb and quota_mb < atual.quota_mb:
                erro = f"Reduzir ou remover a cota ({atual.quota_mb} MB) não é suportado com dados no lugar."

            if erro:
                log_audit(request, "SAMBA", "UPSERT_SHARE", target=alvo, status="NEGADO", details=erro)
                messages.error(request, erro)
                return redirect("samba")

            name = raw_name
            with transaction.atomic():
                SambaShare.objects.update_or_create(
                    name=name,
                    defaults={
                        "path": f"/srv/samba/{name}",
                        "comment": comment,
                        "valid_users": ",".join(valid_users),
                        "write_list": ",".join(write_list),
                        "quota_mb": quota_mb,
                        "read_only": read_only,
                        "browseable": True,
                        "created_by": request.user.username,
                    },
                )
                ok, msg = apply_samba_configuration()
                if not ok:
                    transaction.set_rollback(True)
            detalhe = (f"usuarios={','.join(valid_users)} escrita={','.join(write_list) or ('todos' if not read_only else 'ninguem')} "
                       f"cota={f'{quota_mb}MB' if quota_mb else 'sem cota'} | {msg}")
            log_audit(request, "SAMBA", "UPSERT_SHARE", target=alvo, status="SUCESSO" if ok else "ERRO", details=detalhe)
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
                tinha_cota = bool(sh.quota_mb)
                with transaction.atomic():
                    sh.delete()
                    ok, msg = apply_samba_configuration()
                    if not ok:
                        transaction.set_rollback(True)
                if ok and tinha_cota:
                    _, qmsg = remove_samba_quota(sh_name)
                    msg = f"{msg} Cota desmontada; imagem arquivada (dados preservados). {qmsg}"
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
    shares = list(SambaShare.objects.all())
    for sh in shares:
        sh.usage = get_share_usage(sh.path) if sh.quota_mb else None
    ctx.update({
        "shares": shares,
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

            # T-VDI-02: cotas e capacidade validadas ANTES de acionar o agente (ADR-003).
            ram_perfil = VDI_PROFILE_RAM_MB.get(profile)
            max_por_usuario = int(os.getenv("VDI_MAX_POR_USUARIO", "1"))
            max_total = int(os.getenv("VDI_MAX_INSTANCIAS", "2"))
            motivo = None
            if ram_perfil is None:
                motivo = f"Perfil '{profile}' não é permitido."
            elif not re.match(r"^LAB-[A-Z0-9_-]{2,32}$", instance_name):
                motivo = "Nome de instância inválido. Use o formato LAB-NOME (ex.: LAB-ALUNO-02)."
            elif VdiInstance.objects.filter(instance_name=instance_name).exists():
                motivo = f"A instância {instance_name} já existe. Pedido repetido ignorado, nada foi duplicado."
            elif VdiInstance.objects.filter(owner=owner).count() >= max_por_usuario:
                motivo = f"Cota atingida: {owner} já possui {max_por_usuario} instância(s) VDI."
            elif VdiInstance.objects.count() >= max_total:
                motivo = f"Capacidade do laboratório atingida ({max_total} instâncias)."
            else:
                inv_ok, inv = vdi_inventory()
                if not inv_ok:
                    # Fail-closed: sem inventário não há como validar a RAM do host.
                    motivo = "Agente VDI indisponível: não foi possível conferir a capacidade do host."
                else:
                    livre = inv.get("host", {}).get("ram_available_mb", 0)
                    nomes = {v.get("name", "").upper() for v in inv.get("vms", [])}
                    if instance_name in nomes:
                        motivo = f"A VM {instance_name} já existe no VirtualBox. Pedido repetido ignorado."
                    elif livre < ram_perfil:
                        motivo = f"RAM insuficiente no host: {livre} MB disponíveis e o perfil exige {ram_perfil} MB."
            if motivo:
                log_audit(request, "VDI", "PROVISION_VM", target=instance_name, status="NEGADO", details=f"{motivo} Agente não foi acionado.")
                messages.error(request, f"Provisionamento recusado: {motivo}")
                return redirect("vdi")

            # Reserva transacional: o registro existe antes da clonagem, então um clique duplo não duplica a VM.
            try:
                with transaction.atomic():
                    rdp_port = get_next_rdp_port()
                    reserva = VdiInstance.objects.create(
                        instance_name=instance_name,
                        owner=owner,
                        profile=profile,
                        rdp_port=rdp_port,
                        status="PROVISIONING",
                        created_by=request.user.username,
                    )
            except IntegrityError:
                log_audit(request, "VDI", "PROVISION_VM", target=instance_name, status="NEGADO", details="Reserva concorrente detectada. Agente não foi acionado.")
                messages.error(request, f"Provisionamento recusado: {instance_name} já está sendo provisionada.")
                return redirect("vdi")

            ok, data = vdi_provision(instance_name, owner, profile, rdp_port)
            if ok:
                vm_info = data.get("vm", {})
                reserva.status = vm_info.get("state", "running").upper()
                reserva.uuid = vm_info.get("uuid", "") or ""
                reserva.save(update_fields=["status", "uuid"])
                msg = f"Instância {instance_name} provisionada e iniciada (RDP porta {rdp_port})."
                log_audit(request, "VDI", "PROVISION_VM", target=instance_name, status="SUCESSO", details=msg)
                messages.success(request, msg)
            else:
                reserva.delete()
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
