# 7. Validação do acesso externo

Teste feito em 2026-11-26, de um computador fora da VM, pelo IP público do LB
`poi-atividades` (150.165.85.77).

| Aplicação | Endereço externo | Caminho |
|---|---|---|
| `api-cpu-bound` | `http://150.165.85.77:21081` | LB :21081 → VM :30081 → Service → Pod :8000 |
| `api-io-bound` | `http://150.165.85.77:21082` | LB :21082 → VM :30082 → Service → Pod :3000 |
| `api-memory-bound` | `http://150.165.85.77:21083` | LB :21083 → VM :30083 → Service → Pod :3000 |

```console
$ curl "http://150.165.85.77:21081/primes/count?limit=1000000"
{"limit":1000000,"count":78498}

$ curl -X POST "http://150.165.85.77:21082/write?valor=20"
{"requestId":"90ee5b37-35b6-46e2-8b33-64f7b3576a55","value":20,"sizeBytes":1048576,"filePath":"/data/90ee5b37-35b6-46e2-8b33-64f7b3576a55.txt","blockSizeBytes":65536,"syncCount":16,"writeMs":8.063154000323266,"syncMs":2576.2384849996306,"durationMs":2585.8973819999956}

$ curl "http://150.165.85.77:21083/memory?valor=24"
{"value":24,"length":16777216,"bytes":16777216}
```

## Leitura dos resultados

- **`api-cpu-bound`:** 78.498 primos até 1.000.000, o valor correto.
- **`api-io-bound`:** gravou 1 MiB em `/data` (o `emptyDir`) com 16 `fsync`. Dos 2,59 s
  totais, 2,58 s foram de `fsync` (cerca de 160 ms por sincronização) e só 8 ms de
  escrita. O gargalo é a confirmação no armazenamento da VM, como esperado para uma
  carga de I/O.
- **`api-memory-bound`:** alocou e preencheu 16 MiB (2^24 bytes).
