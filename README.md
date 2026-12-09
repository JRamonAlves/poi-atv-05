# Atividade 5 (parte 1) - POI - Grupo 21

Cluster Kubernetes com Minikube em uma VM da cloud OpenStack do LSD, com três
aplicações acessíveis pelo Load Balancer do OpenStack.

```
cliente -> IP do LB:porta -> IP da VM:NodePort -> Service -> Pod
```

## Progresso

- [x] 1. Inventário e limpeza: [docs/01-inventario-e-limpeza.md](docs/01-inventario-e-limpeza.md)
- [x] 2. VM com Ubuntu 22.04/24.04, 4 vCPUs e 8 GB de RAM: [docs/02-vm.md](docs/02-vm.md)
- [x] 3. Cluster Kubernetes com Minikube: [docs/03-cluster.md](docs/03-cluster.md)
- [x] 4. Deploy das três aplicações, com justificativa dos workloads: [docs/04-deploy.md](docs/04-deploy.md)
- [x] 5. Exposição das aplicações: [docs/05-exposicao.md](docs/05-exposicao.md)
- [x] 6. Load Balancer do OpenStack: [docs/06-load-balancer.md](docs/06-load-balancer.md)
- [x] 7. Acesso remoto validado pelo IP do LB: [docs/07-validacao.md](docs/07-validacao.md)
- [ ] Formulário respondido

### Atividade 5.2

- [x] metrics-server e VPA instalados: [docs/08-autoscaling.md](docs/08-autoscaling.md)
- [x] Políticas de HPA e VPA
- [x] Experimentos e coleta de métricas
- [x] Gráficos, análise e conclusões

## Acesso

| Aplicação | Endereço | Exemplo |
|---|---|---|
| `api-cpu-bound` | `http://150.165.85.77:21081` | `curl "http://150.165.85.77:21081/primes/count?limit=1000000"` |
| `api-io-bound` | `http://150.165.85.77:21082` | `curl -X POST "http://150.165.85.77:21082/write?valor=20"` |
| `api-memory-bound` | `http://150.165.85.77:21083` | `curl "http://150.165.85.77:21083/memory?valor=24"` |

## Aplicações

Vindas da atividade 2, com o código em [`apps/`](apps). Detalhes em
[docs/aplicacoes.md](docs/aplicacoes.md).

| Aplicação | Tecnologia | Porta padrão | Endpoint |
|---|---|---|---|
| `api-cpu-bound` | FastAPI | 8000 | `GET /primes/count?limit=1000000` |
| `api-io-bound` | NestJS | 3000 | `POST /write?valor=20` |
| `api-memory-bound` | NestJS | 3000 | `GET /memory?valor=24` |
