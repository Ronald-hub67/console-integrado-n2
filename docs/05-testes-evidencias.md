# 05. Plano de Testes, Experimento Samba e Evidências

Os testes foram feitos pelo fluxo real do console (views do Django), com os usuários de demonstração
`admin_n2`, `operador_n2` e `leitor_n2`. Cada linha cita os IDs do `AuditLog` (`/auditoria/`) que
comprovam o resultado. Testes executados no próprio servidor via cliente de teste do Django aparecem com IP `127.0.0.1`.
Evidências textuais sanitizadas (sem senhas, tokens ou chaves) ficam em `evidencias/`.

## Resultados

| ID | Objetivo | Passos | Esperado | Resultado | AuditLog / evidência |
|---|---|---|---|---|---|
| T-AUTH | Login e auditoria de autenticação | senha errada, depois certa | NEGADO e depois SUCESSO | ✔ Aprovado | 1, 2, 3, 4, 26 |
| T-SVC | Controle de serviços pela lista fechada | parar/iniciar vsftpd, dovecot, postfix, apache2 | systemctl executado e registrado | ✔ Aprovado (id 5: vsftpd ainda não instalado, corrigido) | 5–11, 20, 21, 27, 28 |
| T-DNS-01 | Criar registros A com validação | criar `app`, `alex`, `levi` | zona validada, `rndc reload`, `dig` responde | ✔ Aprovado | 12, 22, 29 |
| T-DNS-SERIAL | Serial sobe em toda publicação, inclusive exclusão | criar e excluir `teste-serial` | 2026120321 → 2026120400 → 2026120401, `named-checkzone` OK, `dig SOA` igual | ✔ Aprovado (04/12) | 58, 59; `evidencias/T-DNS-SERIAL-exclusao.txt` |
| T-DHCP-01 | Reservas Kea | criar e excluir `estacao-01` e `estacao-02` | `kea-dhcp4 -t` OK e Kea aplicado | ✔ Aprovado (id 13: arquivo inexistente na 1ª tentativa, corrigido) | 13, 14, 15, 23, 24 |
| T-DHCP-02 | Conflito de IP/MAC | reservar IP já usado por outra estação | NEGADO, Kea intocado | ✔ Aprovado | 32, 33, 41, 42 |
| T-SMB-01 | Compartilhamentos Samba | criar `projetos`, `projetos-01`, `projeto` | `testparm` OK, `smbd` recarregado | ✔ Aprovado | 16, 25, 30 |
| T-VDI-01 | Provisionar instância | `LAB-ALUNO-01`, perfil-leve | clone em modo texto, 1 vCPU, ~956 MiB, IP 192.168.100.20, RDP 127.0.0.1:3391 | ✔ Aprovado (17–19: falhas de clone/timeout antes da imagem-base em modo texto) | 17, 18, 19, 31 |
| T-VDI-02 | Cotas, capacidade e idempotência | repetir pedido, exceder cota, perfil inválido, RAM insuficiente, agente fora do ar | NEGADO **sem acionar o agente** | ✔ Aprovado | 38–40, 43, 44, 46, 47, 52–54 (45: sensor que provou que o agente não é chamado) |
| T-SEG | RBAC | Leitor tenta escrever no DNS e no VDI; Operador tenta excluir VM | NEGADO com mensagem amigável | ✔ Aprovado | 34, 37, 48, 49 |
| T-AUD | Auditoria completa | conferir usuário, perfil, IP, alvo e detalhe nos testes acima | todos os campos preenchidos | ✔ Aprovado | 41–54 |
| T-VDI-04 | Excluir instância pelo console | Leitor e Operador tentam; Administrador exclui | 2× NEGADO, 1× SUCESSO; VM e discos removidos; base e VMs de infraestrutura intactas | ✔ Aprovado (03/12 22:27) | 55, 56, 57; `evidencias/T-VDI-04-estado-pos-exclusao.txt` |
| T-SUDO | Permissões do sudoers | `chmod 440` em `hostnamectl`, `journalctl_logs`, `tail_logs`; `visudo -c` | `-r--r----- root root`, sintaxe OK | ⏳ ver seção T-SUDO | `evidencias/T-SUDO-HTTPS.txt` |
| T-HTTPS | Painel por HTTPS | abrir `https://192.168.56.10/login/`; testar 8000 de fora | 200 no 443; 8000 recusada externamente; login com CSRF OK | ⏳ ver seção T-HTTPS | `evidencias/T-SUDO-HTTPS.txt` |

## Testes automatizados

`backend/dashboard/tests.py`, executados no servidor com `venv/bin/python manage.py test dashboard.tests`:

* `DnsSerialTests` (5): incremento na mesma hora, virada de dia, sequência, maior serial entre as zonas e zona inexistente.
* `ClientIpTests` (3): IP real atrás do proxy, valor forjado no `X-Forwarded-For` ignorado e acesso direto.

Resultado em 04/12: `Ran 8 tests ... OK`.

## Defeitos encontrados e corrigidos

| Defeito | Evidência | Correção |
|---|---|---|
| Serial DNS repetido quando duas alterações caíam na mesma hora (`%Y%m%d%H`); a exclusão não era percebida por secundários/caches | AuditLog 35/36 e 50/51 com o mesmo serial 2026120321 | `next_dns_serial()`: `max(AAAAMMDD00, atual + 1)` e `.bak` antes de publicar |
| Falha ao publicar a zona deixava o banco diferente do BIND | revisão de código | Gravação e publicação na mesma transação, desfeita em caso de erro |
| IP da auditoria vinha do 1º valor do `X-Forwarded-For` (o cliente pode forjar) | revisão de código | Só confia no cabeçalho vindo do proxy local e usa o último valor |
| Arquivos do sudoers com 0644 | `ls -l /etc/sudoers.d` | 0440 root:root (T-SUDO) |

## Experimento Samba (desempenho sob carga)

Ainda não executado com medições registradas. Ver `docs/06-limitacoes.md`.
