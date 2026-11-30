# ADR-001: Comunicação Remota, Privilégio Mínimo e Recuperação Independente do SSH

* **Status:** Aceito
* **Data:** 2026-11-30
* **Contexto:** O console administrativo precisa gerenciar serviços do sistema (Apache, vsftpd, Postfix, Dovecot, OpenSSH, BIND 9, Kea e Samba) sem executar a aplicação web como `root`, prevenindo injeção de comandos e evitando a perda irreversível de controle caso o próprio serviço `ssh` seja parado pelo painel.

## Alternativas Avaliadas

1. **Execução direta via SSH com usuário `root` e comandos concatenados em shell:** Simples de implementar, mas viola o princípio do menor privilégio, expõe o sistema a command injection e perde totalmente o canal de controle se o `sshd` for interrompido.
2. **Conta técnica dedicada com `sudoers` restrito (`shell=False`) + agente local independente:** A aplicação roda com usuário sem privilégios, executa apenas binários autorizados via lista de argumentos estruturados e mantém um canal local autenticado (socket/serviço auxiliar no Debian) para recuperar o SSH caso seja parado.

## Decisão

Adotar a **Alternativa 2**, combinando execução por lista fechada (*allowlist*) com `subprocess.run(..., shell=False)`, fila de tarefas persistente no banco de dados (distinguindo `solicitada`, `em execução`, `concluída`, `falha` e `resultado desconhecido`) e mecanismo local de recuperação do OpenSSH.

## Consequências

* **Positivas:** Elimina risco de escalonamento arbitrário de privilégios; garante auditoria com ID de correlação; permite restabelecer o SSH pelo console sem depender exclusivamente do console gráfico do hipervisor.
* **Negativas:** Exige manutenção explícita do arquivo `/etc/sudoers.d/console_n2` sempre que novos binários administrativos forem incorporados.