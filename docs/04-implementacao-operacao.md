# 04. Implementação, Implantação e Manual Operacional

Este documento é o manual de operação do console: como subir o ambiente, publicar uma versão,
voltar atrás e onde ficam os registros.

## Perfis de acesso (RBAC)

O perfil é calculado em `get_user_role()` (`backend/dashboard/views.py`) e repetido em
`get_role_label()` (`backend/dashboard/services.py`), que grava o perfil em cada registro de auditoria.

| Perfil | Como é atribuído | Usuário de demonstração |
|---|---|---|
| Administrador | grupo `Administrador`, `is_superuser` ou usuário `admin_n2` | `admin_n2` |
| Operador | grupo `Operador` ou usuário `operador_n2` | `operador_n2` |
| Leitor | qualquer outro usuário autenticado | `leitor_n2` |

### Matriz de permissões

| Módulo / operação | Leitor | Operador | Administrador |
|---|:-:|:-:|:-:|
| Dashboard, métricas, logs e auditoria (consulta) | ✔ | ✔ | ✔ |
| DNS: consultar e testar com `dig` | ✔ | ✔ | ✔ |
| DNS: criar, alterar e excluir registros | ✘ | ✔ | ✔ |
| DHCP: criar, alterar e excluir reservas | ✘ | ✔ | ✔ |
| Samba: compartilhamentos e usuários SMB | ✘ | ✔ | ✔ |
| Serviços: iniciar, parar e reiniciar (`servicos_action`) | ✘ | ✔ | ✔ |
| Recuperação do SSH | ✘ | ✔ | ✔ |
| Arquivos (FTP): enviar e excluir | ✘ | ✔ | ✔ |
| E-mail: enviar e responder | ✘ | ✔ | ✔ |
| VDI: provisionar e parar instâncias | ✘ | ✔ | ✔ |
| VDI: excluir instâncias | ✘ | ✘ | ✔ |
| SSH: alterar o hostname | ✘ | ✘ | ✔ |

Toda tentativa de escrita sem permissão é recusada com mensagem amigável e registrada em
`/auditoria/` com status `NEGADO`. Escritas permitidas ficam registradas com `SUCESSO` ou `ERRO`.

### Criação do perfil Operador

No servidor, usando o venv do console (a senha é digitada de forma interativa e não fica em arquivo):

```bash
cd /opt/console_n2
venv/bin/python manage.py shell -c "from django.contrib.auth.models import Group, User; g,_=Group.objects.get_or_create(name='Operador'); u,_=User.objects.get_or_create(username='operador_n2'); u.groups.add(g); u.is_staff=False; u.is_superuser=False; u.save()"
venv/bin/python manage.py changepassword operador_n2
```

## Configuração de produção

* `DJANGO_DEBUG=False` em `/opt/console_n2/.env` (o `console-n2.service` não define
  `Environment=DJANGO_DEBUG`, então vale o valor do `.env`). Com isso, erros e URLs inexistentes
  não exibem traceback.
* Segredos (`DJANGO_SECRET_KEY`, `VDI_AGENT_TOKEN`) ficam apenas no `.env` do servidor, fora do Git.
  Desde a entrega final, `settings.py` **não sobe** com `DJANGO_DEBUG=False` sem `DJANGO_SECRET_KEY`
  (a antiga chave fixa de desenvolvimento ficou só no histórico do Git e não é usada no servidor). Gerar com
  `venv/bin/python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"`).
* `DJANGO_SECURE_COOKIES=True` no `.env`: cookies de sessão e CSRF só trafegam por HTTPS.
* `DJANGO_CSRF_TRUSTED_ORIGINS` (opcional): por padrão `https://console.empresa.test`,
  `https://192.168.56.10` e `https://192.168.100.10`.

## HTTPS (Apache como proxy reverso)

| Item | Local |
|---|---|
| Vhost 443 e redirecionamento 80→443 de `console.empresa.test` | `infra/apache/console-n2-ssl.conf` → `/etc/apache2/sites-available/` |
| Django só em `127.0.0.1:8000` | `infra/systemd/console-n2.service.d/localhost.conf` → `/etc/systemd/system/console-n2.service.d/` |
| Certificado (público) | `/etc/ssl/certs/console-n2.crt`: autoassinado, 365 dias, SAN `console.empresa.test`, `192.168.56.10`, `192.168.100.10` |
| Chave privada | `/etc/ssl/private/console-n2.key` (root, 0600). **Nunca copiar para o repositório** (`*.key`, `*.crt` e `*.pem` estão no `.gitignore`) |
| Instalação | `sudo bash ~/n2-deploy/n2-root-setup.sh` (cópia de `infra/scripts/n2-root-setup.sh`) |

O Apache sempre sobrescreve `X-Forwarded-Proto`, e o Django usa `SECURE_PROXY_SSL_HEADER`. Isso só é
seguro porque a porta 8000 não aceita conexões de fora. O site da Parte 1 continua em `http://` na porta 80.
O navegador mostra um aviso porque o certificado é autoassinado. Não foi ativado HSTS de propósito,
para não travar os navegadores do laboratório num certificado de teste.

Para voltar ao modo anterior: `sudo a2dissite console-n2-ssl`,
`sudo rm /etc/systemd/system/console-n2.service.d/localhost.conf`, `sudo systemctl daemon-reload`,
reiniciar `apache2` e `console-n2` e definir `DJANGO_SECURE_COOKIES=False`.

## Subir o ambiente (ordem)

1. No Windows, conferir RAM livre (Gerenciador de Tarefas). A Debian usa 2 GB, e cada instância VDI usa 1 GiB.
2. Ligar a Debian sem janela:
   `& "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" startvm virtual-debian --type headless`
3. Subir o agente VDI no Windows: em `host-agent\`, `.venv\Scripts\python.exe agent.py`
   (o token fica em `host-agent\.env`, fora do Git). Testar: `http://192.168.56.1:8765/health`.
4. Abrir `https://192.168.56.10/` (ou `https://console.empresa.test/` a partir da rede interna).
5. Opcional: ligar `virtual-ubuntu` como cliente de DHCP, DNS e SMB.

## Publicar uma nova versão do código

1. No Windows: `git status` limpo e testes ok.
2. Copiar os arquivos alterados para `/opt/console_n2/...`, antes salvando uma cópia
   `arquivo.py.bak-AAAAMMDDHHMM` no servidor.
   Copiar a partir de `git archive HEAD` (sempre LF), não da cópia de trabalho do Windows, que pode estar em CRLF.
   Teste de implantação do zero em diretório temporário: `tests/deploy-teste.sh` (T-DEP).
3. `venv/bin/python manage.py check` e `venv/bin/python manage.py test dashboard.tests`.
4. `sudo systemctl restart console-n2.service` (liberado sem senha) e conferir
   `sudo journalctl -u console-n2.service -n 50`.
5. Se der problema, voltar o `.bak` e reiniciar de novo.

## Samba (serviço exclusivo)

* Criar/alterar pasta: `/samba/` → nome, usuários autorizados, quem grava, somente leitura, cota (MB).
* Credencial SMB: `/samba/` → usuário Linux existente + senha (vai direto para o `smbpasswd`, nunca para o banco ou o log).
* Ampliar cota: salvar de novo com um valor maior (online). Reduzir é recusado.
* Remover pasta com cota: a imagem vira `/srv/samba-cotas/<nome>.img.removido-<data>` (dados preservados).
* Helper root: `/usr/local/sbin/n2-samba-cota {aplicar|status|remover}` (cópia versionada em `infra/scripts/`).
* Usuários técnicos de teste: `n2smb_rw` e `n2smb_ro` (sem login no sistema); as senhas SMB são definidas pelo painel e não ficam versionadas.

## Onde olhar quando algo falha

| Sintoma | Verificar |
|---|---|
| Painel não abre | `systemctl status apache2 console-n2`; `/var/log/apache2/console-n2-ssl-error.log` |
| 403 CSRF no login | acessar por um endereço que esteja em `CSRF_TRUSTED_ORIGINS`, sempre com `https://` |
| VDI "Agente indisponível" | agente rodando no Windows? `http://192.168.56.1:8765/health` |
| VDI "RAM insuficiente" | proteção esperada (T-VDI-02): liberar memória no host |
| DNS não atualiza | `/etc/bind/zones/*.bak` tem a versão anterior; `named-checkzone empresa.test /etc/bind/zones/db.empresa.test` |
| Samba: "Espaço insuficiente" | cota cheia: ver uso em `/samba/` ou `n2-samba-cota status <nome>`; ampliar pelo painel |
| Samba: erro 67 logo após reiniciar | cache do cliente Windows: aguardar ~30 s |
| Quem fez o quê | `/auditoria/` no painel (tabela `AuditLog`) |
