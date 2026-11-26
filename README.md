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
- [ ] 6. Load Balancer do OpenStack: [docs/06-load-balancer.md](docs/06-load-balancer.md)
- [ ] 7. Acesso remoto validado pelo IP do LB
- [ ] Formulário respondido

## Aplicações

Vindas da atividade 2, com o código em [`apps/`](apps). Detalhes em
[docs/aplicacoes.md](docs/aplicacoes.md).

| Aplicação | Tecnologia | Porta padrão | Endpoint |
|---|---|---|---|
| `api-cpu-bound` | FastAPI | 8000 | `GET /primes/count?limit=1000000` |
| `api-io-bound` | NestJS | 3000 | `POST /write?valor=20` |
| `api-memory-bound` | NestJS | 3000 | `GET /memory?valor=24` |
