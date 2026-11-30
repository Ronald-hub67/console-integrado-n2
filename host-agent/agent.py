import os
import re
import shutil
import subprocess
from typing import Literal, Optional

import psutil
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field

load_dotenv()

AGENT_TOKEN = os.getenv("VDI_AGENT_TOKEN", "")
BASE_VM_NAME = os.getenv("VDI_BASE_VM_NAME", "BASE-LINUX-v1")
ALLOWED_SUBNET_PREFIX = os.getenv("VDI_ALLOWED_CLIENT_PREFIX", "192.168.56.")

# Localiza VBoxManage no Windows ou Linux
VBOX_MANAGE = shutil.which("VBoxManage") or r"C:\Program Files\Oracle\VirtualBox\VBoxManage.exe"

# Perfis autorizados ajustados ao hardware do host (8 GB RAM)
ALLOWED_PROFILES = {
    "perfil-leve": {"cpus": 1, "memory_mb": 1024, "label": "1 vCPU / 1 GiB RAM"},
    "perfil-padrao": {"cpus": 2, "memory_mb": 1536, "label": "2 vCPUs / 1.5 GiB RAM"},
}

# Nomes de VMs protegidas que nunca podem ser alteradas ou excluidas pelo agente
PROTECTED_VMS = {
    BASE_VM_NAME.lower(),
    "debian",
    "debian-n2",
    "virtual-debian",
    "ubuntu",
    "virtual-ubuntu",
}

VM_NAME_PATTERN = re.compile(r"^LAB-[A-Z0-9_-]{2,32}$")

app = FastAPI(
    title="Agente VDI VirtualBox - Projeto Final N2",
    version="1.0.0",
    description="Executor autenticado de operacoes delimitadas no VirtualBox do host fisico.",
)


def verify_token(authorization: Optional[str] = Header(default=None)) -> None:
    if not AGENT_TOKEN or AGENT_TOKEN == "substitua-por-token-compartilhado-seguro":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Token do agente nao configurado no ambiente.",
        )
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Cabecalho Authorization Bearer ausente ou invalido.",
        )
    token = authorization.removeprefix("Bearer ").strip()
    if token != AGENT_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token de autenticacao recusado.",
        )


def validate_instance_name(vm_name: str) -> str:
    clean_name = vm_name.strip().upper()
    if clean_name.lower() in PROTECTED_VMS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Operacao bloqueada: '{vm_name}' e uma VM protegida da infraestrutura.",
        )
    if not VM_NAME_PATTERN.match(clean_name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nome de instancia invalido. Use o padrao LAB-<IDENTIFICADOR> (letras, numeros, _ ou -).",
        )
    return clean_name


def run_vbox(args: list[str], timeout_sec: int = 60) -> subprocess.CompletedProcess:
    if not os.path.exists(VBOX_MANAGE) and shutil.which(VBOX_MANAGE) is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Executavel VBoxManage nao encontrado no host.",
        )
    try:
        return subprocess.run(
            [VBOX_MANAGE, *args],
            capture_output=True,
            text=True,
            shell=False,
            timeout=timeout_sec,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=f"Timeout ({timeout_sec}s) executando VBoxManage {args[0]}. Estado remoto desconhecido; reconciliar antes de repetir.",
        ) from exc


def parse_vm_list(raw_output: str) -> list[dict]:
    vms = []
    for line in raw_output.splitlines():
        match = re.match(r'^"(.+?)"\s+\{([0-9a-fA-F-]+)\}$', line.strip())
        if match:
            vms.append({"name": match.group(1), "uuid": match.group(2)})
    return vms


class ProvisionRequest(BaseModel):
    instance_name: str = Field(..., examples=["LAB-ALUNO-01"])
    profile: Literal["perfil-leve", "perfil-padrao"] = "perfil-leve"
    owner: str = Field(..., min_length=2, max_length=64)
    rdp_port: int = Field(default=3391, ge=3390, le=3499)


class StopRequest(BaseModel):
    force: bool = False


@app.get("/health")
def health_check():
    return {"status": "online", "service": "vdi-host-agent"}


@app.get("/inventory", dependencies=[Depends(verify_token)])
def get_inventory():
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(os.path.abspath(os.sep))

    ver_res = run_vbox(["--version"], timeout_sec=10)
    all_res = run_vbox(["list", "vms"], timeout_sec=15)
    run_res = run_vbox(["list", "runningvms"], timeout_sec=15)

    all_vms = parse_vm_list(all_res.stdout)
    running_uuids = {vm["uuid"] for vm in parse_vm_list(run_res.stdout)}

    for vm in all_vms:
        vm["running"] = vm["uuid"] in running_uuids
        vm["protected"] = vm["name"].lower() in PROTECTED_VMS

    return {
        "host": {
            "cpu_logical": psutil.cpu_count(logical=True),
            "cpu_physical": psutil.cpu_count(logical=False),
            "cpu_percent": psutil.cpu_percent(interval=0.3),
            "ram_total_mb": round(mem.total / (1024 * 1024)),
            "ram_available_mb": round(mem.available / (1024 * 1024)),
            "ram_used_percent": mem.percent,
            "disk_free_gb": round(disk.free / (1024**3), 2),
        },
        "virtualbox_version": ver_res.stdout.strip(),
        "base_vm": BASE_VM_NAME,
        "profiles": ALLOWED_PROFILES,
        "vms": all_vms,
    }


@app.post("/vms/provision", dependencies=[Depends(verify_token)])
def provision_vm(payload: ProvisionRequest):
    vm_name = validate_instance_name(payload.instance_name)
    profile_cfg = ALLOWED_PROFILES[payload.profile]

    # 1. Evita duplicidade caso a VM ja exista no VirtualBox
    existing = {vm["name"].upper(): vm for vm in parse_vm_list(run_vbox(["list", "vms"], 15).stdout)}
    if vm_name in existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Instancia '{vm_name}' ja existe no hipervisor (UUID {existing[vm_name]['uuid']}).",
        )

    # 2. Clona a imagem-base desligada
    clone_res = run_vbox(
        ["clonevm", BASE_VM_NAME, "--name", vm_name, "--register"],
        timeout_sec=180,
    )
    if clone_res.returncode != 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha ao clonar imagem base '{BASE_VM_NAME}': {clone_res.stderr.strip()}",
        )

    # 3. Configura CPU, RAM, novo MAC unico e porta VRDE/RDP do VirtualBox
    mod_res = run_vbox(
        [
            "modifyvm",
            vm_name,
            "--cpus",
            str(profile_cfg["cpus"]),
            "--memory",
            str(profile_cfg["memory_mb"]),
            "--macaddress1",
            "auto",
            "--vrde",
            "on",
            "--vrdeport",
            str(payload.rdp_port),
        ],
        timeout_sec=30,
    )
    if mod_res.returncode != 0:
        run_vbox(["unregistervm", vm_name, "--delete"], timeout_sec=60)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha ao configurar hardware da VM (rollback executado): {mod_res.stderr.strip()}",
        )

    # Registra metadados de proprietario no GuestProperty do VirtualBox
    run_vbox(["guestproperty", "set", vm_name, "/LabVDI/Owner", payload.owner], timeout_sec=10)
    run_vbox(["guestproperty", "set", vm_name, "/LabVDI/Profile", payload.profile], timeout_sec=10)

    # 4. Inicia a instancia em modo headless
    start_res = run_vbox(["startvm", vm_name, "--type", "headless"], timeout_sec=60)
    if start_res.returncode != 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"VM clonada, mas falhou ao iniciar em modo headless: {start_res.stderr.strip()}",
        )

    info = get_vm_status(vm_name)
    return {
        "status": "provisioned",
        "owner": payload.owner,
        "profile": payload.profile,
        "rdp_port": payload.rdp_port,
        "vm": info,
    }


@app.get("/vms/{vm_name}", dependencies=[Depends(verify_token)])
def get_vm_status(vm_name: str):
    clean_name = validate_instance_name(vm_name)
    res = run_vbox(["showvminfo", clean_name, "--machinereadable"], timeout_sec=15)
    if res.returncode != 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Instancia '{clean_name}' nao encontrada no VirtualBox.",
        )

    data = {}
    for line in res.stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip().strip('"')

    return {
        "name": data.get("name", clean_name),
        "uuid": data.get("UUID"),
        "state": data.get("VMState", "unknown"),
        "cpus": int(data.get("cpus", 0)),
        "memory_mb": int(data.get("memory", 0)),
        "mac_address": data.get("macaddress1"),
        "vrde_enabled": data.get("vrde", "off"),
        "vrde_port": data.get("vrdeport"),
    }


@app.post("/vms/{vm_name}/stop", dependencies=[Depends(verify_token)])
def stop_vm(vm_name: str, payload: StopRequest):
    clean_name = validate_instance_name(vm_name)
    action = "poweroff" if payload.force else "acpipowerbutton"
    res = run_vbox(["controlvm", clean_name, action], timeout_sec=30)
    if res.returncode != 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Nao foi possivel enviar '{action}' para '{clean_name}': {res.stderr.strip()}",
        )
    return {"status": "stop_sent", "action": action, "vm_name": clean_name}


@app.delete("/vms/{vm_name}", dependencies=[Depends(verify_token)])
def delete_vm(vm_name: str):
    clean_name = validate_instance_name(vm_name)
    # Garante que a VM esteja desligada antes de remover
    info = get_vm_status(clean_name)
    if info["state"] == "running":
        run_vbox(["controlvm", clean_name, "poweroff"], timeout_sec=30)

    res = run_vbox(["unregistervm", clean_name, "--delete"], timeout_sec=90)
    if res.returncode != 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha ao excluir instancia '{clean_name}': {res.stderr.strip()}",
        )
    return {"status": "deleted", "vm_name": clean_name}


if __name__ == "__main__":
    import uvicorn

    bind_host = os.getenv("VDI_AGENT_BIND_HOST", "0.0.0.0")
    bind_port = int(os.getenv("VDI_AGENT_BIND_PORT", "8765"))
    uvicorn.run(app, host=bind_host, port=bind_port)