# 04. Implementação, Implantação e Manual Operacional

*(Em preenchimento)*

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
  O valor `django-insecure-...` em `settings.py` é só um fallback de desenvolvimento; em produção
  o `.env` deve definir `DJANGO_SECRET_KEY` (gerar com
  `venv/bin/python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"`).
