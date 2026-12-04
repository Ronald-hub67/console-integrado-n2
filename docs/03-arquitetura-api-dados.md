# 03. Arquitetura, Contratos de API e Dados

## Componentes

```
Navegador ──HTTPS 443──► Apache (proxy) ──HTTP 127.0.0.1:8000──► Django (console-n2.service, usuário ronald)
                                                                   │
                     sudo (lista fechada, shell=False) ◄────────────┤──► BIND 9 / Kea / Samba / systemd
                                                                   │
                     HTTP + Bearer (host-only) ◄────────────────────┘──► host-agent (Windows) ──► VBoxManage.exe
```

* **Django (`backend/`)**: app `dashboard` com views, regras de perfil, auditoria e serviços
  (`services.py`), que montam e validam as configurações.
* **Apache**: termina o TLS (certificado autoassinado) e repassa para o Django com
  `X-Forwarded-Proto: https` e `X-Forwarded-For`.
* **host-agent (`host-agent/agent.py`, FastAPI)**: o único componente que fala com o VirtualBox. Só aceita
  nomes `LAB-*` e recusa VMs protegidas (`BASE-LINUX-v1`, `virtual-debian`, `virtual-ubuntu`...).

## API do agente VDI

Todas as rotas, exceto `/health`, exigem `Authorization: Bearer <VDI_AGENT_TOKEN>`.

| Método e rota | Função | Respostas de erro |
|---|---|---|
| `GET /health` | Verifica se está vivo | — |
| `GET /inventory` | CPU, RAM e disco do host, perfis e VMs (com `running` e `protected`) | 401, 403, 503 |
| `POST /vms/provision` | `{instance_name, profile, owner, rdp_port}`: clona, ajusta CPU/RAM/MAC/VRDE e inicia headless | 400 nome, 403 protegida, 409 já existe, 500 com rollback, 504 timeout |
| `GET /vms/{nome}` | Estado, CPU, RAM, MAC e porta VRDE | 404 |
| `POST /vms/{nome}/stop` | `{force}`: ACPI ou poweroff | 400 |
| `DELETE /vms/{nome}` | Desliga e executa `unregistervm --delete` (VM e discos) | 403 protegida, 404, 500 |

## Modelos (SQLite em `/opt/console_n2/db.sqlite3`)

| Modelo | Campos principais |
|---|---|
| `AuditLog` | timestamp, username, role, source_ip, module, action, target, status (SUCESSO/ERRO/NEGADO), details |
| `DnsRecord` | hostname (único), record_type (A/CNAME), target_value, create_ptr, created_by |
| `DhcpReservation` | hostname, mac_address (único), ip_address (único), description, created_by |
| `SambaShare` | name, path, comment, valid_users, read_only, browseable |
| `VdiInstance` | instance_name (único), owner, profile, rdp_port (único), status, uuid, created_by |

## Fluxo de uma alteração (exemplo: DNS)

1. A view checa o perfil. Se for Leitor, grava `NEGADO` e para.
2. Dentro de uma transação, grava o registro e chama `apply_bind9_configuration()`.
3. O serviço lê as zonas publicadas, calcula o serial seguinte (`AAAAMMDDNN`, sempre maior que o atual),
   guarda `.bak`, escreve as novas zonas e roda `named-checkconf`, `named-checkzone` e `rndc reload`.
4. Se algo falhar, as zonas antigas voltam e a transação é desfeita, mantendo banco e BIND iguais.
5. O resultado vai para o `AuditLog`.
