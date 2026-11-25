# 1. Inventário e limpeza

## Estado inicial (2026-11-25, lido no Horizon)

| VM | Imagem | IP | Flavor | Keypair | Estado | Idade |
|---|---|---|---|---|---|---|
| `grupo-21-vm` | ubuntu-24.04 | 10.5.11.143 | general.small | grupo-21-key | Active / Running | 3 semanas |

A imagem atende ao requisito de sistema operacional, mas o flavor `general.small`
(1 vCPU, 2 GB) não atende ao mínimo de 4 vCPUs e 8 GB. Por isso a VM foi substituída.

## Pendente

- [ ] Load Balancer, listeners, pools e members existentes
- [ ] Volumes, floating IPs e security groups
- [ ] Quota disponível

## Removido

| Recurso | Nome | ID | Data | Motivo |
|---|---|---|---|---|
| VM | `grupo-21-vm` | não anotado | 2026-11-25 | Flavor abaixo do mínimo exigido |
| VM | `vm-k8s-grupo-21` (10.5.11.10) | não anotado | 2026-11-25 | Recriada com outra keypair |
