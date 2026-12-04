# 02. Infraestrutura, Topologia e Migração de Rede

## Máquinas

| Máquina | Papel | Recursos | Redes / IPs |
|---|---|---|---|
| Host físico (Windows 11) | VirtualBox e agente VDI (`host-agent`, porta 8765) | 7,8 GB RAM | Host-only `192.168.56.1` |
| `virtual-debian` (`debian-n2`, Debian 13) | Console Django, Apache, BIND 9, Kea, Samba, vsftpd, Postfix/Dovecot, SSH | 1 vCPU, 2 GB | NAT `10.0.2.15` (enp0s3), interna `192.168.100.10` (enp0s8), host-only `192.168.56.10` (enp0s9) |
| `virtual-ubuntu` | Cliente de testes (DHCP, DNS, SMB) | — | Rede interna, IP por DHCP |
| `BASE-LINUX-v1` | Imagem-base desligada para clones VDI (modo texto, `multi-user.target`) | — | Rede interna |
| `LAB-ALUNO-*` | Instâncias VDI clonadas sob demanda | perfil-leve: 1 vCPU / 1 GiB | Rede interna; RDP do VirtualBox (VRDE) no host, portas 3391+ |

## Segmentos

* **NAT (10.0.2.0/24):** só saída para a internet (atualizações).
* **Rede interna `192.168.100.0/24`:** serviços do laboratório. O Kea escuta apenas em `enp0s8`
  (pool `192.168.100.100–150`, reservas fora do pool). O DHCP nativo do VirtualBox está desligado nesse
  segmento. O BIND 9 responde em `192.168.100.10` e `127.0.0.1`.
* **Host-only `192.168.56.0/24`:** administração. O console chama o agente VDI em
  `http://192.168.56.1:8765` com token Bearer, e o aluno acessa o painel em `https://192.168.56.10`.

## Portas expostas pela Debian

| Porta | Serviço | Observação |
|---|---|---|
| 22 | OpenSSH | chave ed25519 do aluno |
| 53 | BIND 9 | só interfaces interna e loopback |
| 67/UDP | Kea DHCPv4 | só `enp0s8` |
| 80 | Apache | site da Parte 1; `console.empresa.test` redireciona para HTTPS |
| 443 | Apache (TLS) | proxy reverso para o console |
| 445 | Samba | compartilhamentos em `/srv/samba/*` |
| 8000 | Django (`runserver`) | **apenas 127.0.0.1** desde a entrega final |

## Migração da Parte 1 para a Parte 2

Na Parte 1, os nomes vinham de `/etc/hosts` e os IPs eram estáticos. Na Parte 2, os clientes da rede
interna recebem IP, gateway e DNS (`192.168.100.10`) pelo Kea, e os nomes `*.empresa.test` passam
a vir do BIND 9. O console continua acessível pelo IP host-only, independente do DNS.
