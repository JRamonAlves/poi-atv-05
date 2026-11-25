# 1. Inventário e limpeza

## Estado inicial (2026-11-25, lido no Horizon)

| VM | Imagem | IP | Flavor | Keypair | Estado | Idade |
|---|---|---|---|---|---|---|
| `grupo-21-vm` | ubuntu-24.04 | 10.5.11.143 | general.small | grupo-21-key | Active / Running | 3 semanas |

A imagem atende ao requisito de sistema operacional. Falta conferir se o flavor
`general.small` tem 4 vCPUs e 8 GB de RAM.

## Pendente

- [ ] vCPUs e RAM do flavor `general.small`
- [ ] Load Balancer, listeners, pools e members existentes
- [ ] Volumes, floating IPs e security groups
- [ ] Quota disponível

## Removido

| Recurso | Nome | ID | Data | Motivo |
|---|---|---|---|---|
