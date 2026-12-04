# 08. Serviço Exclusivo — Arquivos em Rede com Samba/SMB (Opção 9)

## Registro do serviço exclusivo (seção 8.4)

| Campo | Valor |
|---|---|
| Responsável | Ronald Quaresma Duarte |
| Categoria | 9 — Arquivos em rede (exportações SMB, permissões e cotas; acesso permitido/negado; leitura e escrita concorrente) |
| Software | Samba 4.22 (`smbd`) no Debian 13; cliente SMB nativo do Windows 11; helper próprio de cotas `n2-samba-cota` |
| Problema | No Campus Acopiara, os setores trocam arquivos por pendrive e e-mail, sem controle de quem lê ou grava e sem limite de espaço. O FTP da Parte 1 não integra com o explorador do Windows nem tem permissões por pasta. |
| Utilidade empresarial | Pastas departamentais autenticadas, com quem pode ler, quem pode gravar e quanto espaço cada pasta pode ocupar, tudo administrado pelo console e auditado |
| Operações do console (`/samba/`) | criar/alterar compartilhamento; usuários autorizados (`valid users`); usuários com escrita (`write list`); somente leitura; **cota rígida em MB** (criar e ampliar); remover (imagem arquivada sem perda de dados); credencial SMB (`smbpasswd`); sessões ativas (`smbstatus`); iniciar/parar/reiniciar `smbd` (`/servicos/`) |
| Recursos | ~25 MB de RAM para o `smbd`; disco: cota de cada pasta em `/srv/samba-cotas/<nome>.img`; portas 445/TCP na rede interna e na host-only |
| Testes | T-EXT-01, T-EXT-02, T-SMB-01, experimento E-SMB (abaixo e no doc 05) |
| Validação do professor | *(registrar data/assinatura da validação da categoria)* |

## Como funciona

```
Painel /samba  ──►  views.samba_view  ──► valida nome, usuários (existem no Linux), descrição, cota
                                         │
                                         ├─► n2-samba-cota aplicar <nome> <MB>   (sudo sem senha, args validados)
                                         │      imagem ext4 de tamanho fixo → montada em /srv/samba/<nome> (fstab, loop)
                                         ├─► gera /etc/samba/smb.conf  → testparm -s → restart smbd
                                         │      (falhou? volta o smb.conf anterior e desfaz a transação no banco)
                                         └─► AuditLog (SUCESSO / ERRO / NEGADO)
```

* **Permissões:** `valid users` define quem entra; com "somente leitura", só quem está em `write list`
  grava. No disco, tudo é feito como `ronald` (`force user`), então a decisão de acesso é do Samba e
  fica visível no painel.
* **Cota rígida:** cada compartilhamento com cota é um sistema de arquivos próprio. Quando enche, o kernel
  devolve `ENOSPC` e o Windows mostra "Espaço insuficiente no disco". A cota pode ser ampliada com dados no
  lugar (`resize2fs` online). Reduzir é recusado, para não arriscar os dados. O ext4 reserva parte do espaço
  para metadados: uma cota de 32 MB oferece ~26 MB úteis, e uma de 64 MB, ~55 MB.
* **Segurança:** descrição e listas de usuários passam por validação estrita. Antes, uma quebra de linha
  permitia injetar diretivas como `root preexec` no `smb.conf`, que roda como root (AuditLog 60–64 mostram as
  tentativas negadas). O Samba aceita só SMB2 ou superior, só nas redes interna e host-only (`hosts allow`), e
  `map to guest = Never`.

## Comandos de verificação (seção 12.3)

```bash
systemctl show smbd -p ActiveState -p SubState
testparm -s                                   # sintaxe e compartilhamentos carregados
sudo smbstatus -b                             # sessões ativas
sudo /usr/local/sbin/n2-samba-cota status cota-teste   # total/usado/livre da cota
findmnt /srv/samba/cota-teste                 # cota montada (loop ext4)
smbclient -L 127.0.0.1 -U n2smb_rw            # lista compartilhamentos com autenticação
```

## Resultados dos testes funcionais

| Teste | Resultado | Evidência |
|---|---|---|
| T-EXT-01 — rw grava (SHA-256 confere), ro só lê, ro não grava nem apaga, ro barrado em pasta alheia, senha errada recusada, gravação acima da cota recusada | ✔ 10/10 casos | `evidencias/T-EXT-01-samba-acesso.txt`; AuditLog 67–70 |
| T-EXT-02 — cota cheia → diagnóstico (18/26 MB) → console amplia para 64 MB → regravação ok; redução negada; `smbd` parado pelo painel → cliente falha → painel religa → cliente volta | ✔ | `evidencias/T-EXT-02-samba-falha-correcao.txt`; AuditLog 71–74 |
| Validação contra injeção no `smb.conf` | ✔ 5 tentativas negadas, `smb.conf` intacto | AuditLog 60–64; `SambaValidacaoTests` |

## Experimento E-SMB: leitura e escrita concorrente

### Hipótese

**H1:** para o mesmo servidor, a mesma pasta e os mesmos arquivos, o SMB entrega vazão agregada maior que o
SFTP/SCP (OpenSSH), principalmente em arquivos pequenos, porque reaproveita a sessão autenticada e não cifra cada
transferência. **H2:** a vazão agregada do SMB cresce com o número de clientes concorrentes até um teto imposto
pelo ambiente (1 vCPU e placa de rede emulada), a partir do qual cada cliente passa a receber uma fração igual.

### Carga e método

| Item | Valor |
|---|---|
| Servidor | `virtual-debian`: 1 vCPU, 2 GB de RAM, placa Intel 82540EM emulada, Samba 4.22 e OpenSSH |
| Cliente | Windows 11 (host), rede host-only 192.168.56.0/24, sessão SMB aberta antes com `net use` (usuário `n2smb_rw`) e SCP com a chave SSH já existente |
| Alvo | compartilhamento `experimento` (`/srv/samba/experimento`), o mesmo diretório para os dois protocolos |
| Fatores | protocolo (SMB × SFTP/SCP) × operação (escrita, leitura) × tamanho (1, 10 e 100 MB) × clientes simultâneos (1, 2 e 4) |
| Repetições | 3 por combinação: **108 medições agregadas, 252 transferências individuais**, nenhuma falha |
| Concorrência | um processo por cliente (`Start-Job`), todos com largada sincronizada no mesmo instante UTC; cada cliente usa um arquivo próprio (dados aleatórios, sem compressão possível) |
| Script | `tests/samba-bench.ps1` (sem senhas; reproduzível) |
| Dados brutos | `evidencias/samba-experimento/medicoes-por-cliente.csv`, `medicoes-agregadas.csv`, `resumo.csv` |

### Métricas

* **Vazão agregada (MB/s)** = tamanho × clientes ÷ tempo de parede (do primeiro início ao último fim). Média e
  desvio-padrão amostral (n = 3).
* **Vazão por cliente (MB/s)** = tamanho ÷ tempo do próprio cliente; mostra a divisão entre clientes (justiça).
* **CPU do servidor (%)** = ocupação lida de `/proc/stat` antes e depois de cada rodada.
* **Falhas** = transferências com erro.

### Resultados (média ± desvio-padrão da vazão agregada, MB/s)

**Escrita (cliente → servidor)**

| Tamanho | Clientes | SMB | SFTP | SMB ÷ SFTP | CPU SMB | CPU SFTP |
|---|---|---|---|---|---|---|
| 1 MB | 1 | 13,87 ± 10,77 | 1,86 ± 0,17 | 7,5× | 70 %¹ | 16 % |
| 1 MB | 2 | 18,84 ± 8,47 | 2,08 ± 0,06 | 9,1× | 8 % | 19 % |
| 1 MB | 4 | 25,15 ± 6,32 | 2,13 ± 0,08 | 11,8× | 8 % | 22 % |
| 10 MB | 1 | 44,07 ± 1,47 | 6,16 ± 0,68 | 7,2× | 16 % | 33 % |
| 10 MB | 2 | 43,78 ± 1,49 | 6,57 ± 0,88 | 6,7× | 14 % | 38 % |
| 10 MB | 4 | 43,09 ± 10,75 | 6,60 ± 0,25 | 6,5× | 14 % | 43 % |
| 100 MB | 1 | 30,91 ± 5,66 | 11,89 ± 1,09 | 2,6× | 53 % | 70 % |
| 100 MB | 2 | 28,78 ± 11,20 | 12,12 ± 2,69 | 2,4× | 61 % | 76 % |
| 100 MB | 4 | 43,06 ± 1,56 | 13,61 ± 0,91 | 3,2× | 57 % | 79 % |

**Leitura (servidor → cliente)**

| Tamanho | Clientes | SMB | SFTP | SMB ÷ SFTP | CPU SMB | CPU SFTP |
|---|---|---|---|---|---|---|
| 1 MB | 1 | 12,70 ± 2,53 | 1,75 ± 0,34 | 7,3× | 11 % | 19 % |
| 1 MB | 2 | 13,92 ± 6,49 | 2,08 ± 0,19 | 6,7× | 10 % | 20 % |
| 1 MB | 4 | 18,50 ± 0,33 | 2,07 ± 0,08 | 8,9× | 6 % | 23 % |
| 10 MB | 1 | 24,07 ± 1,39 | 6,70 ± 0,27 | 3,6× | 15 % | 32 % |
| 10 MB | 2 | 18,65 ± 5,94 | 6,94 ± 0,14 | 2,7× | 23 % | 40 % |
| 10 MB | 4 | 22,33 ± 1,21 | 6,19 ± 0,34 | 3,6× | 25 % | 46 % |
| 100 MB | 1 | 22,88 ± 0,52 | 8,07 ± 0,31 | 2,8× | 57 % | 78 % |
| 100 MB | 2 | 20,69 ± 2,89 | 9,00 ± 0,21 | 2,3× | 75 % | 82 % |
| 100 MB | 4 | 23,25 ± 0,12 | 7,72 ± 0,60 | 3,0× | 71 % | 86 % |

¹ Valor isolado de uma repetição com 100 % de CPU (as outras duas ficaram baixas); com arquivos de 1 MB a
rodada dura décimos de segundo e qualquer atividade de fundo pesa na média.

**Divisão entre clientes (100 MB, 4 clientes):** SMB escrita 10,4–11,2 MB/s por cliente, leitura 5,79–5,85 MB/s;
SFTP escrita 3,2–3,7 MB/s, leitura 1,8–2,1 MB/s. Nenhum cliente ficou para trás: a banda é dividida de forma igual.

**Arquivos pequenos (1 MB, 1 cliente):** o SFTP leva 0,50–0,74 s por arquivo, quase tudo no início do `scp` e no
aperto de mão SSH; o SMB leva 0,04–0,14 s porque a sessão já está aberta.

### Comparação e análise

* **H1 confirmada.** O SMB foi mais rápido em todas as 18 combinações: de 2,3× (arquivos grandes, onde pesa a
  transferência em si) a 11,8× (arquivos pequenos com 4 clientes, onde pesa o custo fixo de cada conexão SSH).
* **Custo de CPU.** Com 100 MB e 4 clientes, o SMB grava 43 MB/s usando 57 % da única vCPU, enquanto o SFTP grava
  13,6 MB/s usando 79 %. Por MB/s, o SFTP gasta cerca de 4,4× mais CPU, por causa da criptografia de cada byte.
  Com 1 vCPU, isso já limita o SFTP: perto de 80–86 % de CPU, mais clientes não trazem mais vazão.
* **H2 confirmada em parte.** Com arquivos de 1 MB, a vazão agregada do SMB sobe com os clientes (escrita
  13,9 → 25,2 MB/s; leitura 12,7 → 18,5 MB/s), porque um cliente aproveita o tempo morto do outro. Com 10 e
  100 MB o SMB já bate no teto do ambiente com um cliente só: **~43–44 MB/s na escrita e ~23 MB/s na leitura**.
  Daí em diante, mais clientes só dividem a mesma banda (44 → 22 → 11 MB/s por cliente na escrita de 10 MB).
* **Leitura mais lenta que escrita.** No SMB a leitura ficou em ~23 MB/s contra ~43 MB/s na escrita, com CPU do
  servidor até mais alta (57–75 %). A causa provável é o caminho de transmissão da placa emulada 82540EM no
  VirtualBox, mas isso não foi isolado neste experimento.
* **Variação.** Os desvios maiores (até ±11 MB/s) aparecem em rodadas curtas ou na combinação 100 MB × 2
  clientes, em que uma das três repetições ficou abaixo das outras. Nas combinações com 4 clientes os desvios
  são pequenos (±0,1 a ±1,6 MB/s, fora a escrita de 1 e 10 MB).
* **Estabilidade.** As 252 transferências terminaram sem erro, com até 4 clientes gravando ou lendo ao mesmo
  tempo na mesma pasta.

### Limites do experimento

* Rede e servidor virtuais no mesmo notebook: o teto de ~44 MB/s é do ambiente (placa emulada e 1 vCPU), não do
  Samba. Em rede física de 1 Gbit/s os números absolutos seriam outros; a comparação entre protocolos continua
  válida porque os dois rodaram nas mesmas condições.
* Um único cliente físico (Windows) simulando até 4 clientes: CPU, disco e rede do host são compartilhados. A
  `virtual-ubuntu` não foi usada como segundo cliente porque precisa de 3 GB e o host não tinha RAM livre.
* Cache quente no servidor (sem `drop_caches` entre rodadas): a leitura mede rede e protocolo, não o disco.
* O lado SFTP usa um `scp` novo por arquivo (custo de conexão incluído de propósito, que é o uso real de quem
  envia arquivos avulsos); um cliente SFTP com sessão persistente reduziria a diferença nos arquivos pequenos.
* A CPU é medida na janela entre duas leituras de `/proc/stat` que inclui a espera da largada sincronizada; em
  rodadas curtas o percentual fica diluído.
* Só 3 repetições por combinação: as médias bastam para comparar protocolos (diferenças de 2× a 12×), mas não para
  separar diferenças pequenas entre 1, 2 e 4 clientes quando o desvio é alto.

### Conclusão

Para o problema do Campus Acopiara (pastas departamentais acessadas pelo explorador do Windows), o SMB é a escolha
certa frente à alternativa já disponível no servidor (SFTP/SCP): é de 2,3× a 11,8× mais rápido, gasta bem menos
CPU por MB transferido e mantém a banda dividida igualmente entre clientes simultâneos, sem falhas. No ambiente do
laboratório, o servidor sustenta ~43 MB/s de gravação agregada e ~23 MB/s de leitura agregada; com 4 usuários ao
mesmo tempo, cada um grava ~11 MB/s e lê ~6 MB/s, o suficiente para documentos e planilhas de escritório. Para mais
usuários, o próximo gargalo é a vCPU única e a placa emulada: dar 2 vCPUs à VM e usar a placa `virtio-net`
seriam os primeiros ajustes, a medir com o mesmo script.
