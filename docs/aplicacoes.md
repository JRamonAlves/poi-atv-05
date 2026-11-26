# Aplicações: fatos que afetam o deploy

Código copiado do commit `7a7c2c1` do repositório da atividade 2
(`2026-1-UFCG-POI/atv-02`) para [`apps/`](../apps), sem alterações.

| | `api-cpu-bound` | `api-io-bound` | `api-memory-bound` |
|---|---|---|---|
| Porta padrão | 8000 | 3000 (`PORT`) | 3000 (`PORT`) |
| Grava em disco | não | sim, em `FILE_OUTPUT_DIR` (padrão `data/`) | não |
| Limite da entrada no código | `limit` até 500.000.000 | sem limite | sem limite |
| Dockerfile | existe | falta | falta |
| `GET /` | sem rota | sem rota | sem rota |

## Consequências

- **Dockerfiles:** é preciso criar os de `api-io-bound` e `api-memory-bound`.
- **Health check:** nenhuma aplicação define `GET /`, e a `api-io-bound` não tem
  nenhuma rota GET. Probes e health monitor do LB precisam considerar isso; um
  teste TCP é uma opção.
- **Memória:** `api-memory-bound` aloca `2^valor` bytes, e `api-cpu-bound` também
  usa muita memória com `limit` alto. Definir `resources.limits` nas duas.
- **Disco:** `api-io-bound` mantém um arquivo por requisição e não apaga nenhum.

## Decisões pendentes

- [ ] Tipo de workload de cada aplicação, com justificativa
- [ ] Persistência da `api-io-bound`
- [ ] Portas do LB e NodePorts (definir antes de criar o cluster)
