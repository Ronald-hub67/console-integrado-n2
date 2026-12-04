# 05. Plano de Testes, Experimento Samba e Evidências

Os testes foram feitos pelo fluxo real do console (views do Django), com os usuários de demonstração
`admin_n2`, `operador_n2` e `leitor_n2`. Cada linha cita os IDs do `AuditLog` (`/auditoria/`) que
comprovam o resultado. Testes executados no próprio servidor via cliente de teste do Django aparecem com IP `127.0.0.1`.
Evidências textuais sanitizadas (sem senhas, tokens ou chaves) ficam em `evidencias/`.

## Resultados

| ID | Objetivo | Passos | Esperado | Resultado | AuditLog / evidência |
|---|---|---|---|---|---|
| T-BASE | Estado base do servidor | identificação, interfaces, serviços, portas, disco/RAM, `kea-dhcp4 -t` | serviços do projeto `active`/`enabled`, 8000 só em 127.0.0.1, Kea válido | ✔ Aprovado (04/12 17:27) | `evidencias/T-BASE-T-DNS.txt` |
| T-DNS | Zonas direta e reversa coerentes | `named-checkconf`, `named-checkzone` nas 2 zonas, `dig` A/PTR/SOA | sintaxe OK, serial 2026120401 nas 2 zonas, A e PTR batem | ✔ Aprovado (04/12 17:27) | `evidencias/T-BASE-T-DNS.txt` |
| T-DEP | Implantação reproduzível a partir do Git | `git archive HEAD` → diretório temporário, venv novo, `pip install -r`, `check`, `migrate`, `test`, `runserver` em 127.0.0.1:8099; comparar hashes com `/opt/console_n2` | sobe sem ajustes manuais e é igual à produção | ✔ Aprovado no 2º ciclo (1º: faltava `requests` no `requirements.txt`, corrigido) | `evidencias/T-DEP-deploy-reproduzivel.txt`; `tests/deploy-teste.sh` |
| T-SYNC | Produção = código versionado | sha256 dos 32 arquivos de `backend/` no HEAD × `/opt/console_n2` | 32/32 iguais; `check` sem erros; HTTPS responde | ✔ Aprovado (04/12; 8 diferiam só em CRLF, alinhados) | `evidencias/T-SYNC-backend.txt` |
| T-AUTH | Login e auditoria de autenticação | senha errada, depois certa | NEGADO e depois SUCESSO | ✔ Aprovado | 1, 2, 3, 4, 26 |
| T-SVC | Controle de serviços pela lista fechada | parar/iniciar vsftpd, dovecot, postfix, apache2 | systemctl executado e registrado | ✔ Aprovado (id 5: vsftpd ainda não instalado, corrigido) | 5–11, 20, 21, 27, 28 |
| T-DNS-01 | Criar registros A com validação | criar `app`, `alex`, `levi` | zona validada, `rndc reload`, `dig` responde | ✔ Aprovado | 12, 22, 29 |
| T-DNS-SERIAL | Serial sobe em toda publicação, inclusive exclusão | criar e excluir `teste-serial` | 2026120321 → 2026120400 → 2026120401, `named-checkzone` OK, `dig SOA` igual | ✔ Aprovado (04/12) | 58, 59; `evidencias/T-DNS-SERIAL-exclusao.txt` |
| T-DHCP-01 | Reservas Kea | criar e excluir `estacao-01` e `estacao-02` | `kea-dhcp4 -t` OK e Kea aplicado | ✔ Aprovado (id 13: arquivo inexistente na 1ª tentativa, corrigido) | 13, 14, 15, 23, 24 |
| T-DHCP-02 | Conflito de IP/MAC | reservar IP já usado por outra estação | NEGADO, Kea intocado | ✔ Aprovado | 32, 33, 41, 42 |
| T-SMB-01 | Compartilhamentos Samba | criar `projetos`, `projetos-01`, `projeto` | `testparm` OK, `smbd` recarregado | ✔ Aprovado | 16, 25, 30 |
| T-VDI-01 | Provisionar instância | `LAB-ALUNO-01`, perfil-leve | clone em modo texto, 1 vCPU, ~956 MiB, IP 192.168.100.20, RDP 127.0.0.1:3391 | ✔ Aprovado (17–19: falhas de clone/timeout antes da imagem-base em modo texto) | 17, 18, 19, 31 ; `evidencias/T-VDI-01-rdp-login.png`, `evidencias/T-VDI-01-clone-console.png` |
| T-VDI-02 | Cotas, capacidade e idempotência | repetir pedido, exceder cota, perfil inválido, RAM insuficiente, agente fora do ar | NEGADO **sem acionar o agente** | ✔ Aprovado | 38–40, 43, 44, 46, 47, 52–54 (45: sensor que provou que o agente não é chamado) |
| T-SEG | RBAC | Leitor tenta escrever no DNS e no VDI; Operador tenta excluir VM | NEGADO com mensagem amigável | ✔ Aprovado | 34, 37, 48, 49 |
| T-AUD | Auditoria completa | conferir usuário, perfil, IP, alvo e detalhe nos testes acima | todos os campos preenchidos | ✔ Aprovado | 41–54 |
| T-VDI-04 | Excluir instância pelo console | Leitor e Operador tentam; Administrador exclui | 2× NEGADO, 1× SUCESSO; VM e discos removidos; base e VMs de infraestrutura intactas | ✔ Aprovado (03/12 22:27) | 55, 56, 57; `evidencias/T-VDI-04-estado-pos-exclusao.txt` |
| T-SUDO | Permissões do sudoers | `chmod 440` em `hostnamectl`, `journalctl_logs` e `tail_logs`; `visudo -c` | `-r--r----- root root`, sintaxe OK | ✔ Aprovado (04/12) | `evidencias/T-SUDO-HTTPS.txt` |
| T-HTTPS | Painel por HTTPS | do Windows: GET `https://192.168.56.10/login/`, porta 8000, POST com e sem token CSRF | 200 em TLS 1.3; 8000 recusada; cookie `Secure`; login com CSRF processado; sem token = 403; IP real no AuditLog | ✔ Aprovado (04/12) | AuditLog 65 (IP 192.168.56.1); `evidencias/T-SUDO-HTTPS.txt` |
| T-EXT-01 | Samba: permissões e cota no cliente Windows real | rw grava/lê com SHA-256; ro lê mas não grava nem apaga; ro fora de `valid users`; senha errada; gravar 40 MB em cota de 32 MB | 10 casos conforme o esperado | ✔ Aprovado 10/10 (04/12) | AuditLog 67–70; `evidencias/T-EXT-01-samba-acesso.txt` |
| T-EXT-02 | Samba: falha controlada, correção e reteste | encher a cota → ampliar pelo console → regravar; tentar reduzir; parar `smbd` pelo painel → religar | falha observada, correção pelo console, reteste ok | ✔ Aprovado (04/12) | AuditLog 71–74; `evidencias/T-EXT-02-samba-falha-correcao.txt` |
| T-SMB-SEG | Injeção no `smb.conf` pelo painel | quebra de linha em usuários, usuário inexistente, `write list` fora de `valid users`, cota absurda, nome `../etc` | NEGADO, `smb.conf` intacto | ✔ Aprovado (04/12) | AuditLog 60–64 |

## Testes automatizados

`backend/dashboard/tests.py`, executados no servidor com `venv/bin/python manage.py test dashboard.tests`:

* `DnsSerialTests` (5): incremento na mesma hora, virada de dia, sequência, maior serial entre as zonas e zona inexistente.
* `ClientIpTests` (3): IP real atrás do proxy, valor forjado no `X-Forwarded-For` ignorado e acesso direto.
* `SambaValidacaoTests` (5): descrição e usuários com quebra de linha, acentos preservados, normalização da lista e usuário inexistente.

Resultado em 04/12: `Ran 13 tests ... OK`.

Scripts de teste reproduzíveis (sem senhas no repositório): `tests/samba-acesso.ps1` (T-EXT-01), `tests/samba-falha.ps1` (T-EXT-02) e `tests/samba-bench.ps1` (experimento).

## Defeitos encontrados e corrigidos

| Defeito | Evidência | Correção |
|---|---|---|
| Serial DNS repetido quando duas alterações caíam na mesma hora (`%Y%m%d%H`); a exclusão não era percebida por secundários/caches | AuditLog 35/36 e 50/51 com o mesmo serial 2026120321 | `next_dns_serial()`: `max(AAAAMMDD00, atual + 1)` e `.bak` antes de publicar |
| Falha ao publicar a zona deixava o banco diferente do BIND | revisão de código | Gravação e publicação na mesma transação, desfeita em caso de erro |
| IP da auditoria vinha do 1º valor do `X-Forwarded-For` (o cliente pode forjar) | revisão de código | Só confia no cabeçalho vindo do proxy local e usa o último valor |
| Arquivos do sudoers com 0644 | `ls -l /etc/sudoers.d` | 0440 root:root (T-SUDO) |
| Descrição e usuários do Samba iam sem validação para o `smb.conf` (injeção de `root preexec`) | revisão de código | `clean_samba_comment` e `parse_samba_users`, mais checagem também na geração (T-SMB-SEG) |
| Samba sem cotas, item exigido pela opção 9 | enunciado, seção 8.4 | Cota rígida por imagem ext4 em loop (`n2-samba-cota`) |
| Migração `0001_initial.py` ausente do repositório | `git ls-files` | copiada do servidor; nova `0002` |
| `requests` (e dependências) fora do `requirements.txt`: implantação do zero falhava no `manage.py check` | T-DEP, 1º ciclo | dependências fixadas com as versões da produção; reteste aprovado |
| Arquivos publicados com CRLF (cópia de trabalho do Windows anterior ao `.gitattributes`) | T-SYNC: hash diferente, conteúdo igual | servidor alinhado ao `git archive HEAD`; publicar a partir do `git archive`, não da cópia de trabalho |

## Experimento Samba (desempenho sob carga)

Executado em 04/12: SMB × SFTP/SCP, 1/2/4 clientes simultâneos, arquivos de 1/10/100 MB, 3 repetições (108 medições, 252 transferências, 0 falhas). O SMB foi de 2,3× a 11,8× mais rápido e gastou ~4× menos CPU por MB; teto do ambiente ~43 MB/s na escrita e ~23 MB/s na leitura. Hipótese, método, resultados e limites em [`docs/08-servico-exclusivo-samba.md`](08-servico-exclusivo-samba.md#experimento-e-smb-leitura-e-escrita-concorrente); dados brutos em `evidencias/samba-experimento/`.
