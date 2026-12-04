# 01. Visão, Requisitos e Rastreabilidade

## Visão

Console web único (Django) para administrar, monitorar e auditar os serviços de rede do
laboratório (Debian `debian-n2`) e provisionar desktops virtuais sob demanda (VDI) no
VirtualBox do computador físico. O cenário é o laboratório do IFCE, Campus Acopiara.
Ninguém precisa entrar no servidor por SSH para tarefas do dia a dia: toda alteração passa pelo console,
é validada antes de ser aplicada e fica registrada na auditoria.

## Requisitos funcionais

| ID | Requisito |
|---|---|
| RF-01 | Autenticação com três perfis: Administrador, Operador e Leitor |
| RF-02 | Dashboard com CPU, RAM, disco, uptime e latência HTTP |
| RF-03 | Iniciar, parar e reiniciar serviços autorizados (Apache, vsftpd, Postfix, Dovecot, SSH, BIND 9, Kea, Samba) |
| RF-04 | DNS interno: CRUD de registros A/CNAME na zona `empresa.test` com PTR em `100.168.192.in-addr.arpa` |
| RF-05 | DHCP: escopo dinâmico na rede interna, concessões ativas e CRUD de reservas por MAC sem conflito |
| RF-06 | VDI: provisionar, consultar, parar e excluir instâncias clonadas de `BASE-LINUX-v1` |
| RF-07 | VDI: cotas por usuário, limite total e verificação de RAM do host antes de clonar |
| RF-08 | Serviço exclusivo (Opção 9): compartilhamentos SMB com permissões (`valid users`, `write list`) e **cotas rígidas**; provar acesso permitido/negado e medir leitura/escrita concorrente |
| RF-09 | Auditoria persistente de sucesso, erro e tentativa negada (usuário, perfil, IP, módulo, alvo) |
| RF-10 | Arquivos (FTP), e-mail local e logs (`journalctl`), herdados da Parte 1 |

## Requisitos não funcionais

| ID | Requisito |
|---|---|
| RNF-01 | Menor privilégio: o console roda como `ronald` e só executa binários liberados no sudoers, com `shell=False` |
| RNF-02 | Validar antes de aplicar e desfazer em caso de falha (`named-checkzone`, `kea-dhcp4 -t`, `testparm`) |
| RNF-03 | Segredos (`DJANGO_SECRET_KEY`, `VDI_AGENT_TOKEN`, chave TLS) só no servidor, nunca no Git |
| RNF-04 | Tráfego do painel cifrado (HTTPS no Apache), Django sem acesso direto pela rede |
| RNF-05 | Caber num host de 8 GB de RAM (perfis VDI de 1 GiB / 1,5 GiB, cota padrão de 2 instâncias) |
| RNF-06 | VMs de infraestrutura protegidas contra alteração ou exclusão pelo agente |

## Rastreabilidade

| Requisito | Implementação | Teste (doc 05) | Evidência |
|---|---|---|---|
| RF-01, RF-09 | `views.py` (`get_user_role`, `check_can_write`), `services.log_audit` | T-SEG, T-AUD | AuditLog 34, 37, 48, 49, 55, 56 |
| RF-03 | `services.control_system_service` (lista fechada `MANAGED_SERVICES`) | T-SVC | AuditLog 6–11, 20–21, 27–28 |
| RF-04 | `services.apply_bind9_configuration`, `next_dns_serial` | T-DNS-01, T-DNS-SERIAL | AuditLog 12, 22, 29, 58, 59; `evidencias/T-DNS-SERIAL-exclusao.txt` |
| RF-05 | `services.apply_kea_configuration`, conflito no `views.dhcp_view` | T-DHCP-01, T-DHCP-02 | AuditLog 15, 23, 24, 32, 33, 41, 42 |
| RF-06 | `host-agent/agent.py`, `views.vdi_view` | T-VDI-01, T-VDI-04 | AuditLog 31, 57; `evidencias/T-VDI-04-estado-pos-exclusao.txt` |
| RF-07 | `views.vdi_view` (cota, limite, RAM, idempotência) | T-VDI-02 | AuditLog 38–40, 43–47, 52–54 |
| RF-08 | `services.apply_samba_configuration`, `apply_samba_quota`, `infra/scripts/n2-samba-cota` | T-SMB-01, T-EXT-01, T-EXT-02, T-SMB-SEG, E-SMB | AuditLog 16, 25, 30, 60–64, 67–74; `evidencias/T-EXT-0*`, `evidencias/samba-experimento/` |
| RNF-01 | `/etc/sudoers.d/console_n2`, `subprocess.run([...])` | T-SUDO | `visudo -c` (doc 05) |
| RNF-03 | `.gitignore`, `settings.py` (sem chave fixa com `DEBUG=False`) | revisão | `git grep` sem segredos |
| RNF-04 | `infra/apache/console-n2-ssl.conf`, drop-in systemd | T-HTTPS | doc 05 |
| RNF-06 | `PROTECTED_VMS` no agente | T-VDI-04 | UUIDs e snapshots iguais antes/depois |
