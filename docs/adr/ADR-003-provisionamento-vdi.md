# ADR-003: Agente HTTP Autenticado via Rede Host-Only para Provisionamento VDI

* **Status:** Aceito
* **Data:** 2026-11-30
* **Contexto:** O Incremento 3 exige provisionar desktops virtuais sob demanda a partir de uma imagem-base (`BASE-LINUX-v1`) no VirtualBox instalado no computador físico (Windows 11, 8 GB RAM), enquanto o console Django executa dentro da VM Debian.

## Alternativas Avaliadas

1. **Virtualização aninhada (*Nested Virtualization*) dentro da VM Debian:** Inviável devido ao consumo elevado de memória e sobrecarga de CPU no host físico de 8 GB RAM.
2. **Conexão SSH do Debian para o host Windows:** Introduz complexidade de configuração de OpenSSH Server no Windows e dificulta o retorno estruturado de inventário e erros tipados.
3. **Agente REST leve (FastAPI) no host Windows via rede Host-Only (`192.168.56.1:8765`):** Expõe apenas endpoints delimitados que acionam `VBoxManage.exe` sem shell, protegido por token Bearer e isolado da rede externa.

## Decisão

Adotar a **Alternativa 3**, implementando `host-agent/agent.py` no host físico Windows e mantendo a reserva transacional de capacidade/cotas no banco do backend Django antes de enfileirar a clonagem.

## Consequências

* **Positivas:** Separação limpa entre plano de controle (Debian) e hipervisor (Windows); coleta real de CPU/RAM/disco do host físico via `psutil`; bloqueio nativo contra exclusão de VMs protegidas (`BASE-LINUX-v1`, `Debian`, `Ubuntu`).
* **Negativas:** Requer que o agente esteja em execução no host físico antes da solicitação de instâncias e exige reconciliação de estado caso ocorra timeout ou queda do agente durante uma clonagem.