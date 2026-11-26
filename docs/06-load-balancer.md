# 6. Load Balancer do OpenStack

## 6.1 LB utilizado

O projeto tem dois LBs chamados `poi-atividades`, compartilhados entre os grupos.
Nenhum dos dois foi alterado; só foram **adicionados** listeners do grupo 21.

| VIP | IP público | Criado em | Provisionamento | Uso |
|---|---|---|---|---|
| 10.5.8.242 | 150.165.85.77 | 2026-10-23 | Active | **Usado** |
| 10.5.9.107 | (nenhum) | 2026-11-03 | Error | Ignorado |

- O `Operating Status: Error` do LB usado vem de membros de outros listeners, possivelmente
  VMs já apagadas, e não impede novos listeners.
- Provider: amphora. Rede da VIP: a mesma subnet da VM (`10.5.8.0/22`).
- Não havia listeners do grupo 21 de atividades anteriores para remover.

## 6.2 Listeners

Portas escolhidas com o número do grupo (`21` + final do NodePort). O Octavia recusa
uma porta já ocupada no mesmo LB, então não há risco de conflito com outros grupos.

Criados pelo Horizon (Network → Load Balancers → `poi-atividades` → Create Listener):

| Listener | Protocolo | Porta no LB | Algoritmo | Member | Monitor |
|---|---|---|---|---|---|
| `api-cpu-bound-grupo-21` | TCP | 21081 | ROUND_ROBIN | 10.5.9.150:30081 | TCP |
| `api-io-bound-grupo-21` | TCP | 21082 | ROUND_ROBIN | 10.5.9.150:30082 | TCP |
| `api-memory-bound-grupo-21` | TCP | 21083 | ROUND_ROBIN | 10.5.9.150:30083 | TCP |

Cada listener tem seu próprio pool, com um member (a VM) e um health monitor TCP.

Logo após a criação, `api-memory-bound-grupo-21` aparecia como `Pending Create`, e os
outros dois já estavam `Online / Active`. Os três responderam no teste externo (seção 7).

Por que TCP: as aplicações não têm rota HTTP de saúde (a `api-io-bound` só tem um
`POST`). O LB repassa a conexão, e o monitor só verifica se a porta aceita conexão.
