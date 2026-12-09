# 8. Atividade 5.2: provisionamento automático com HPA e VPA

Continuação da atividade 5.1, no mesmo cluster Minikube (1 nó, 4 vCPUs, 6 GB).

## 8.1 Instalação

### metrics-server (base do HPA)

O HPA decide com base no uso de CPU e memória dos pods, que vem do metrics-server.
No Minikube, ele é um addon:

```bash
minikube addons enable metrics-server
kubectl -n kube-system rollout status deployment/metrics-server
kubectl top nodes
kubectl top pods
```

A resolução padrão do addon é de 60 s. Ela foi reduzida para 15 s, para o HPA
reagir mais rápido dentro dos 6 minutos de cada teste:

```bash
kubectl -n kube-system get deploy metrics-server -o yaml \
  | sed 's/--metric-resolution=60s/--metric-resolution=15s/' | kubectl apply -f -
```

### Vertical Pod Autoscaler (VPA) 1.8.1

O VPA não vem no Minikube. Foi instalado com o script oficial do projeto
`kubernetes/autoscaler`:

```bash
git clone --depth 1 https://github.com/kubernetes/autoscaler.git
cd autoscaler
git fetch --depth 1 origin tag vertical-pod-autoscaler-1.8.1   # o vpa-up.sh muda para essa tag
cd vertical-pod-autoscaler
./hack/vpa-up.sh
kubectl -n kube-system wait --for=condition=Available \
  deploy/vpa-admission-controller deploy/vpa-recommender deploy/vpa-updater --timeout=180s
```

O clone raso (`--depth 1`) não traz as tags, e o `vpa-up.sh` falhou com
`fatal: invalid reference: vertical-pod-autoscaler-1.8.1` até a tag ser baixada.

O script cria os CRDs `VerticalPodAutoscaler` e `VerticalPodAutoscalerCheckpoint`,
as permissões (RBAC), os certificados do webhook e três componentes:

| Componente | Função |
|---|---|
| `vpa-recommender` | Lê o histórico de uso e calcula a recomendação de CPU e memória |
| `vpa-updater` | Remove (evict) os pods cujos requests estão fora da faixa recomendada |
| `vpa-admission-controller` | Ao criar um pod, troca os requests pela recomendação |

## 8.2 Políticas

O enunciado permite uma política de cada tipo. HPA e VPA nunca rodam juntos na
mesma aplicação: os dois reagiriam às mesmas métricas de CPU e memória e entrariam
em conflito. Cada cenário usa só um deles.

### HPA: [`autoscaling/hpa/hpa.yaml`](../autoscaling/hpa/hpa.yaml)

Um HPA (`autoscaling/v2`) por aplicação, com a mesma política:

| Parâmetro | Valor | Motivo |
|---|---|---|
| Réplicas | mínimo 1, máximo 3 | O nó tem 4 CPUs para as três aplicações e o sistema |
| Meta de CPU | 40% do request | Escala cedo, antes de o pod saturar |
| Meta de memória | 70% do request | Cobre a `api-memory-bound`, que aloca memória a cada requisição |
| Subida | sem estabilização, até dobrar a cada 15 s | Reage dentro de um teste de 6 min |
| Descida | estabilização de 30 s, até 100% a cada 15 s | Devolve recursos logo que a carga cai (padrão: 300 s) |

Com duas métricas, o HPA calcula as réplicas para cada uma e usa a maior.
A utilização é relativa ao request: 40% de CPU equivale a 200m na `api-cpu-bound`
(request de 500m) e a 100m nas outras duas (request de 250m).

### VPA: [`autoscaling/vpa/vpa.yaml`](../autoscaling/vpa/vpa.yaml)

Um VPA por aplicação, com a mesma política:

| Parâmetro | Valor | Motivo |
|---|---|---|
| `updateMode` | `Recreate` | Aplica a recomendação: o updater remove o pod, e o novo nasce com os requests recomendados |
| `minReplicas` | 1 | Por padrão, o updater não remove pods de Deployments com menos de 2 réplicas |
| Recursos controlados | CPU e memória | |
| Faixa permitida | CPU de 100m a 1; memória de 128Mi a 1Gi | Evita recomendações que não caibam no nó |

O VPA ajusta os requests e mantém a proporção entre limit e request do manifesto
(`controlledValues: RequestsAndLimits`, o padrão).

## 8.3 Metodologia

### Cenários

| Cenário | Autoscaler | Pasta de resultados |
|---|---|---|
| Linha de base | nenhum (1 réplica fixa, requests do manifesto) | `resultados/0-base/` |
| HPA | `autoscaling/hpa/hpa.yaml` | `resultados/1-hpa/` |
| VPA | `autoscaling/vpa/vpa.yaml` | `resultados/2-vpa/` |

Cada cenário roda com [`scripts/experimento.sh`](../scripts/experimento.sh), e os três
em sequência com [`scripts/rodar-todos.sh`](../scripts/rodar-todos.sh), dentro de um
`tmux` na VM:

1. **Estado inicial:** remove HPAs e VPAs, reaplica `k8s/`, volta a 1 réplica e reinicia
   os pods (o `emptyDir` da `api-io-bound` fica vazio).
2. Aplica a política do cenário e espera 30 s.
3. Inicia a coleta de métricas ([`scripts/coletar.sh`](../scripts/coletar.sh)), a cada 5 s.
4. Gera carga por 6 min com o k6.
5. Coleta por mais 60 s depois da carga, para ver a volta do autoscaler.

### Carga: [`loadtest/carga.js`](../loadtest/carga.js)

O k6 (imagem `grafana/k6`, rodando na própria VM com `--network host`) usa usuários
virtuais (VUs) em modelo fechado: cada VU envia uma requisição, espera a resposta e
envia a próxima. As três aplicações recebem carga ao mesmo tempo, cada uma com seus VUs:

| Intervalo | VUs por aplicação | Nível |
|---|---|---|
| 0 – 60 s | 2 | baixo |
| 60 – 180 s | sobe de 2 para 8 | médio |
| 180 – 300 s | sobe de 8 para 16 | alto |
| 300 – 360 s | desce de 16 para 2 | volta ao baixo |

| Aplicação | Requisição | Custo |
|---|---|---|
| `api-cpu-bound` | `GET /primes/count?limit=2000000` | Crivo até 2 milhões: CPU |
| `api-io-bound` | `POST /write?valor=14` | 16 KiB e 1 `fsync`: disco |
| `api-memory-bound` | `GET /memory?valor=24` | Aloca e preenche 16 MiB: memória |

O `valor=14` da `api-io-bound` mantém o volume `emptyDir` (limite de 2 GiB) longe do
limite durante os 6 minutos.

### Métricas coletadas

| Métrica | Fonte | Arquivo |
|---|---|---|
| Tempo de resposta (por requisição) | k6 | `k6.csv.gz`, `k6-resumo.json` |
| Vazão (req/s) e erros | k6 | `k6.csv.gz` |
| CPU e memória usadas por pod | `kubectl top pods` (metrics-server) | `top.csv` |
| Réplicas desejadas e prontas | `kubectl get deploy` | `replicas.csv` |
| Requests de CPU e memória de cada pod | `kubectl get pods` | `pods.csv` |
| Estado do HPA (réplicas e utilização) | `kubectl get hpa` | `hpa.csv` |
| Recomendação do VPA (alvo e faixa) | `kubectl get vpa` | `vpa.csv` |
| Eventos (escalonamentos, evictions) | `kubectl get events` | `eventos.txt` |

Os gráficos e a tabela-resumo são gerados por [`analise/analisar.py`](../analise/analisar.py):

```bash
uv run --no-project --with pandas --with matplotlib --with tabulate python analise/analisar.py
```

### Limitações

- **Aplicações em paralelo:** para caber no prazo, as três recebem carga ao mesmo tempo
  e disputam as 4 CPUs do nó. Um pico em uma afeta as outras.
- **Gerador de carga na mesma VM:** o k6 também consome CPU do nó, e o teste não passa
  pelo Load Balancer nem pela rede externa.
- **Uma execução por cenário:** sem repetições, as diferenças pequenas podem ser ruído.
- **Janela curta para o VPA:** o recommender usa um histograma com meia-vida de 24 h.
  Em minutos, a recomendação tem pouca confiança e faixa larga.
