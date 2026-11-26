# 5. Exposição das aplicações

## 5.1 Services NodePort

Cada aplicação tem um Service `NodePort` no mesmo manifesto do seu Deployment
(`k8s/*.yaml`). Com o driver Docker do Minikube, o NodePort abre no IP do nó
(`192.168.49.2`). O `--ports` do `minikube start` publica essas portas no IP da VM
(seção 3.3).

| Aplicação | Service | NodePort | Endereço na VM |
|---|---|---|---|
| `api-cpu-bound` | `api-cpu-bound` | 30081 | `10.5.9.150:30081` |
| `api-io-bound` | `api-io-bound` | 30082 | `10.5.9.150:30082` |
| `api-memory-bound` | `api-memory-bound` | 30083 | `10.5.9.150:30083` |

Por que NodePort, e não LoadBalancer ou Ingress:

- Um Service `LoadBalancer` no Minikube depende do `minikube tunnel`, e o cluster
  não está integrado ao Octavia (o LB do OpenStack).
- Com NodePort, o LB do OpenStack, que fica fora do cluster, usa `IP da VM:NodePort`
  como member, sem componentes extras.

## 5.2 Security group

Regra adicionada ao `grupo-21-sg` pelo Horizon
(Network → Security Groups → `grupo-21-sg` → Manage Rules → Add Rule):

| Direção | Protocolo | Portas | Origem | Descrição |
|---|---|---|---|---|
| Ingress | TCP | 30081 - 30083 | 0.0.0.0/0 | NodePorts do Minikube para o LB |

A origem `10.5.8.0/22` (rede da VM) bastaria para o LB. O grupo optou por
`0.0.0.0/0`. Com o IP flutuante associado à VM, isso também permite acessar os
NodePorts diretamente, sem passar pelo LB.
