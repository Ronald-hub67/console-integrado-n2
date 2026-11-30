# ADR-002: Adoção do BIND 9 e Kea DHCPv4 Isolados na Rede Interna

* **Status:** Aceito
* **Data:** 2026-11-30
* **Contexto:** A infraestrutura da Parte 1 dependia de edição manual de `/etc/hosts` e configuração estática nos clientes. É necessário centralizar a resolução de nomes interna (`empresa.test` e zona reversa) e a atribuição dinâmica/reservada de IPs sem interferir na rede NAT ou na rede física do host.

## Alternativas Avaliadas

1. **`dnsmasq` integrado:** Leve e único binário para DNS e DHCP, porém oferece validação de zonas menos granular e mistura configurações de resolução e concessão no mesmo daemon.
2. **`BIND 9` + `Kea DHCPv4` dedicados:** Serviços padrão de mercado com separação clara de responsabilidades, validadores sintáticos nativos (`named-checkconf`, `named-checkzone` e `kea-dhcp4 -t`) e controle explícito de interfaces.

## Decisão

Adotar **`BIND 9`** para DNS autoritativo interno (`empresa.test` e `100.168.192.in-addr.arpa`) e **`Kea DHCPv4`** escutando **exclusivamente na interface de Rede Interna** (`192.168.100.0/24`), com o servidor DHCP nativo do VirtualBox desativado nesse segmento.

## Consequências

* **Positivas:** Permite validar arquivos antes da recarga sem derrubar o serviço em caso de erro de sintaxe; facilita backup/restauração versionada de zonas e reservas; evita vazamento de pacotes DHCP na rede externa.
* **Negativas:** Exige sincronização cuidadosa do número de *Serial* SOA nas zonas DNS e controle rigoroso da interface de escuta no `kea-dhcp4.conf`.