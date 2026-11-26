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

| Listener | Protocolo | Porta no LB | Pool | Algoritmo | Member | Monitor |
|---|---|---|---|---|---|---|
| `grupo-21-cpu` | TCP | 21081 | `grupo-21-cpu-pool` | ROUND_ROBIN | 10.5.9.150:30081 | TCP |
| `grupo-21-io` | TCP | 21082 | `grupo-21-io-pool` | ROUND_ROBIN | 10.5.9.150:30082 | TCP |

Por que TCP: as aplicações não têm rota HTTP de saúde (a `api-io-bound` só tem um
`POST`). O LB repassa a conexão, e o monitor só verifica se a porta aceita conexão.
