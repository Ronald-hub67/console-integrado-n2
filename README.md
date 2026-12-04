# Console Integrado e Serviços de Rede — Projeto Final N2

Sistema web centralizado desenvolvido para administração, monitoramento e auditoria de serviços de rede em ambiente Linux (Debian/Ubuntu) e provisionamento sob demanda de desktops virtuais (VDI), aplicado ao cenário do **IFCE — Campus Acopiara**.

## Funcionalidades Implementadas

* **Base Operacional (N2 Parte 1):** Autenticação com controle de acesso baseado em perfis (**Administrador**, **Operador** e **Leitor**), métricas em tempo real (CPU, RAM, disco, uptime e latência HTTP), gerenciamento de arquivos via FTP (`vsftpd`), correio local (`Postfix`/`Dovecot`), administração remota (`OpenSSH`) e consulta de logs (`journalctl`).
* **Auditoria Persistente:** Registro imutável de ações, tentativas bloqueadas e alterações de configuração com identificador de correlação e sanitização de dados sensíveis.
* **Incremento 1 — DNS Interno (`BIND 9`):** Gerenciamento de zona direta (`empresa.test`) e reversa (`PTR`), validação prévia (`named-checkconf`/`named-checkzone`), backup e restauração.
* **Incremento 2 — DHCP (`Kea DHCPv4`):** Escopo dinâmico isolado na rede interna, listagem de concessões ativas e CRUD de reservas por endereço MAC.
* **Incremento 3 — Laboratório Virtual sob Demanda (VDI):** Provisionamento automatizado de VMs no VirtualBox via agente HTTP autenticado no host físico, controle de cotas/capacidade e acesso remoto.
* **Incremento 4 — Serviço Exclusivo (Opção 9 — Samba/SMB):** Gestão de compartilhamentos corporativos pelo console, permissões por usuário (`valid users`/`write list`), **cotas rígidas por compartilhamento**, acesso permitido/negado comprovado no cliente Windows e experimento de leitura/escrita concorrente comparado com SFTP ([doc 08](docs/08-servico-exclusivo-samba.md)).

## Documentação e Decisões Arquiteturais

* [01. Visão, Requisitos e Rastreabilidade](docs/01-visao-requisitos.md)
* [02. Infraestrutura, Topologia e Migração de Rede](docs/02-infraestrutura-rede.md)
* [03. Arquitetura, Contratos de API e Dados](docs/03-arquitetura-api-dados.md)
* [04. Implementação, Implantação e Manual Operacional](docs/04-implementacao-operacao.md)
* [05. Plano de Testes, Experimento Samba e Evidências](docs/05-testes-evidencias.md)
* [06. Limitações Conhecidas](docs/06-limitacoes.md)
* [07. Roteiro da Apresentação (10 min)](docs/07-roteiro-apresentacao.md)
* [08. Serviço Exclusivo — Samba/SMB (Opção 9): registro, testes e experimento](docs/08-servico-exclusivo-samba.md)
* [ADRs (Decisões Arquiteturais)](docs/adr/)
* Evidências sanitizadas: [`evidencias/`](evidencias/)
* Infraestrutura versionada (sem segredos): [`infra/`](infra/) — vhost HTTPS, drop-in systemd e script de ajustes root

## Responsável, Versão e Limitações

* **Autor:** Ronald Quaresma Duarte (Engenharia de Software — IFCE Campus Acopiara)
* **Versão:** `entrega-final-n2`
* **Limitações Conhecidas:** O protótipo opera em host único com limite de concorrência ajustado à memória física disponível (8 GB RAM); não implementa alta disponibilidade multi-host nem migração a quente de VMs. Lista completa em [docs/06](docs/06-limitacoes.md).

## Acesso

Painel: `https://192.168.56.10/` (host-only) ou `https://console.empresa.test/` (rede interna). O certificado é autoassinado.