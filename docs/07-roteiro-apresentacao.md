# 07. Roteiro da Apresentação (10 minutos)

**Preparação, antes de começar:** Debian ligada headless, agente VDI rodando, painel aberto em
`https://192.168.56.10/` com três abas logadas (admin_n2, operador_n2 e leitor_n2, em janelas anônimas
diferentes), RAM livre ≥ 1,2 GB para a demonstração VDI e `evidencias/` aberta no explorador.

| Tempo | Bloco | O que mostrar | O que falar |
|---|---|---|---|
| 0:00–1:00 | Problema e visão | slide/README | Um console para administrar a rede do laboratório sem SSH no dia a dia, com tudo auditado |
| 1:00–2:00 | Arquitetura | `docs/03` (diagrama) | Navegador → HTTPS → Apache → Django (só localhost) → sudo restrito; agente VDI no Windows pela host-only com token |
| 2:00–3:30 | DNS | criar `demo` → `dig demo.empresa.test` no painel → excluir | Validação antes de aplicar; serial sobe também na exclusão (mostrar a mensagem "Serial X → Y") |
| 3:30–4:30 | DHCP | tentar reservar o IP de `estacao-01` para outro MAC | Conflito barrado antes de tocar no Kea (NEGADO) |
| 4:30–7:00 | VDI | provisionar `LAB-ALUNO-01` (perfil-leve); abrir `mstsc` em `127.0.0.1:3391`; pedir de novo (idempotência); excluir como admin | Cotas e RAM checadas antes de acionar o agente; VMs de infraestrutura protegidas. **Plano B** se faltar RAM: mostrar a recusa "RAM insuficiente" (também é o comportamento correto) e as evidências T-VDI-01/T-VDI-04 |
| 7:00–8:00 | Segurança e perfis | aba do leitor tentando excluir; `/auditoria/` | RBAC, auditoria com usuário, perfil, IP e status; cadeado HTTPS |
| 8:00–9:00 | **Samba (diferencial)** | no painel: `cota-teste` com uso/cota; no Windows: `\\192.168.56.10\cota-teste` como n2smb_ro (lê, gravar → "acesso negado"); como n2smb_rw, copiar arquivo maior que a cota → "espaço insuficiente"; ampliar a cota no painel e copiar de novo; mostrar o gráfico/tabela do experimento (doc 08) | Opção 9 completa: permissões, cotas rígidas, acesso permitido/negado provado no cliente real e experimento de concorrência com hipótese, métricas, comparação com SFTP e limites |
| 9:00–10:00 | Testes e limitações | `docs/05` e `docs/06` | Plano de testes com IDs da auditoria; limitações assumidas (VRDE sem senha, IP herdado, sem GNOME) e próximos passos |

**Perguntas prováveis**

* *Por que não virtualização aninhada?* RAM do host (ADR-003).
* *E se o agente cair no meio do clone?* Timeout de 180 s, erro registrado e reconciliação antes de repetir (AuditLog 18 e 19).
* *Como evita injeção de comando?* `subprocess.run` com lista de argumentos, `shell=False`, nomes validados por regex e lista fechada de serviços.
