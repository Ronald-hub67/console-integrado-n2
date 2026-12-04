# ADR-004: Escolha do Samba (SMB/CIFS) como Serviço Exclusivo (Opção 9)

* **Status:** Aceito
* **Data:** 2026-11-30
* **Contexto:** O Incremento 4 exige um serviço de rede exclusivo na turma, com administração real pelo console, controle de permissões, persistência e experimento controlado de desempenho sob carga.

## Alternativas Avaliadas

1. **Balanceamento adaptativo (HAProxy/Nginx):** Categoria já reivindicada por outro projeto da turma e demandaria VMs adicionais de backend.
2. **VPN entre redes (WireGuard):** Funcional, mas com menor aderência ao cenário administrativo de compartilhamento departamental de arquivos do campus.
3. **Arquivos em rede com Samba (`smbd` / `smbclient` — Opção 9):** Categoria livre na turma, baixo consumo de memória (~30 MB) e complementar ao servidor FTP existente.

## Decisão

Adotar o **Samba (`smbd`)** como serviço exclusivo (Opção 9), gerenciando compartilhamentos, permissões por usuário (`smbpasswd`) e limites de armazenamento no `/etc/samba/smb.conf` com validação prévia via `testparm -s`.

## Consequências

* **Positivas:** Preserva memória RAM no host físico para suportar 3 VMs ativas simultaneamente nos testes de VDI; oferece validação nativa de configuração (`testparm`) para backup/restauração; permite medir taxa de transferência e latência em leitura/escrita concorrente pelo cliente Ubuntu.
* **Cotas (decisão complementar, 04/12):** cota rígida por compartilhamento usando imagem ext4 em loop montada no caminho do compartilhamento (`n2-samba-cota`), em vez de quotas de usuário no sistema de arquivos raiz. Motivos: não exige remontar `/` com `usrquota`, isola o compartilhamento (encher não afeta o servidor) e permite ampliação online. A diretiva `max disk size` do Samba foi descartada porque só altera o espaço informado ao cliente e não impede a gravação.
* **Negativas:** Exige sincronização entre usuários do sistema Linux e a base de senhas do Samba (`smbpasswd`) no momento do provisionamento de acesso.