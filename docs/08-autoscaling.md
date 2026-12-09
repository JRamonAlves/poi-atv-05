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

## 8.4 Execução

Os três cenários rodaram em sequência em 2026-12-09, de 00:27 a 00:53 (horário da VM, UTC),
sem erros do k6. A pasta de cada cenário em `resultados/` tem os dados brutos e o log.

## 8.5 Resultados

Tabela completa: [`resultados/resumo.md`](../resultados/resumo.md). Latência e vazão
consideram só as respostas HTTP 200; as falhas aparecem em colunas separadas. O
"pico" é a janela de 240 a 300 s, com 12 a 16 VUs por aplicação.

| Aplicação | Cenário | Vazão no pico (req/s) | p95 no pico (s) | Falhas | Réplicas máx. | Requests ao final (CPU / mem.) |
|---|---|---|---|---|---|---|
| `api-cpu-bound` | Sem autoscaling | 1,43 | 11,81 | 0 | 1 | 500m / 256Mi |
| `api-cpu-bound` | HPA | **3,52** | **5,27** | 0 | 3 | 500m / 256Mi |
| `api-cpu-bound` | VPA | 1,55 | 10,68 | 3.318 | 1 | 1000m / 335Mi |
| `api-io-bound` | Sem autoscaling | 13,60 | 3,55 | 0 | 1 | 250m / 128Mi |
| `api-io-bound` | HPA | 24,92 | 1,76 | 0 | 1 | 250m / 128Mi |
| `api-io-bound` | VPA | 25,53 | 1,37 | 1.494 | 1 | 100m / 250Mi |
| `api-memory-bound` | Sem autoscaling | 55,78 | 0,37 | 0 | 1 | 250m / 128Mi |
| `api-memory-bound` | HPA | 101,78 | 0,26 | 0 | 3 | 250m / 128Mi |
| `api-memory-bound` | VPA | **124,48** | **0,18** | 0 | 1 | 1000m / 335Mi |

### Gráficos

Cada figura mostra, ao longo do teste, a latência p95, a vazão, a CPU e a memória usadas
(soma dos pods) e as réplicas prontas, com os três cenários sobrepostos.

![api-cpu-bound](../resultados/graficos/api-cpu-bound.png)

![api-io-bound](../resultados/graficos/api-io-bound.png)

![api-memory-bound](../resultados/graficos/api-memory-bound.png)

Comparação na janela de pico:

![Comparativo no pico](../resultados/graficos/comparativo-pico.png)

Recomendações do VPA ao longo do teste (linha cheia: alvo; faixa: limites inferior e
superior; tracejado: request do pod em execução):

![Recomendações do VPA](../resultados/graficos/vpa-recomendacoes.png)

## 8.6 Análise

### HPA

- **`api-cpu-bound`:** foi o maior ganho do HPA. Aos ~23 s de carga, a CPU estava em 74% do request, e o HPA pediu
  2 réplicas; aos ~44 s, com 174%, pediu 3. As réplicas ficaram prontas aos ~45 s e ~65 s. No pico, a vazão
  foi 2,5 vezes a da linha de base (3,52 contra 1,43 req/s), e o p95 caiu de 11,8 s para
  5,3 s. O uvicorn usa um só processo, e cada pod fica preso a 1 CPU (o limit). Só mais
  pods aumentam a capacidade. Mesmo com 3 réplicas, a utilização seguiu acima de 100% do
  request: o HPA parou no máximo de 3.
- **`api-memory-bound`:** também chegou a 3 réplicas, e a vazão no pico subiu 82%
  (101,8 contra 55,8 req/s). Quem disparou a escala foi a CPU: o Node.js preenche os
  16 MiB em um só núcleo. A memória usada (soma) passou de 600 MiB com 3 pods.
- **`api-io-bound`:** o HPA nunca escalou. A CPU ficou em torno de 10% do request, longe
  da meta de 40%, e a memória abaixo de 70%. O gargalo dessa aplicação é o `fsync`, que
  não aparece nas métricas de CPU e memória. A melhora em relação à linha de base vem de
  fatores externos ao HPA, como a disputa de CPU e disco com as outras aplicações, e não
  deve ser atribuída a ele.

### VPA

- **Recomendações:** o recommender gerou a primeira recomendação cerca de 1 minuto depois
  de criado o VPA (26 s após o início da carga). Para `api-cpu-bound` e `api-memory-bound`, o alvo de CPU foi direto ao
  máximo permitido (1 CPU), porque as duas usavam toda a CPU disponível. Para a
  `api-io-bound`, o VPA **reduziu** a CPU para o mínimo (100m) e aumentou a memória para
  250Mi.
- **Aplicação (`Recreate`):** como os requests estavam fora da faixa recomendada, o updater
  removeu os três pods entre 37 e 46 s de carga. Os novos pods nasceram com os valores
  recomendados. O VPA também escalou o limit na mesma proporção: na `api-memory-bound`,
  request de 1 CPU e limit de 4 CPUs (proporção 1:4 do manifesto).
- **Indisponibilidade:** com uma réplica, cada recriação deixa a aplicação sem pod pronto
  por cerca de 20 s. A `api-cpu-bound` teve 3.318 falhas, e a `api-io-bound` 1.494, quase
  todas em poucos segundos: sem pod pronto, cada VU recebe recusa de conexão na hora e
  tenta de novo. O número de falhas mede a agressividade do gerador, não a duração da
  queda.
- **`api-memory-bound`:** teve o melhor resultado entre todos os cenários (124,5 req/s e
  p95 de 0,18 s no pico). O limit de 4 CPUs deixou o processo usar mais CPU. Não houve
  falhas registradas na troca do pod.
- **`api-cpu-bound`:** o VPA não ajudou. O request subiu para 1 CPU, mas o processo único
  do uvicorn não usa mais que um núcleo. A vazão no pico (1,55 req/s) ficou igual à da
  linha de base, e a aplicação ainda pagou pela queda na troca do pod.
- **Recomendação seguinte não aplicada:** aos ~140 s, o alvo de memória da
  `api-memory-bound` subiu de 335Mi para 454Mi, mas o pod não foi recriado: o request
  continuava dentro da faixa recomendada.

### Comparação

| | HPA | VPA |
|---|---|---|
| Ajusta | número de pods | requests e limits de cada pod |
| Reação | em segundos, sem interromper o serviço | exige recriar o pod (modo `Recreate`), com queda se houver 1 réplica |
| Melhor caso | aplicação limitada por CPU e de processo único (`api-cpu-bound`) | aplicação que usa mais CPU se o limit permitir (`api-memory-bound`) |
| Não ajuda | gargalo fora de CPU e memória (`api-io-bound`) | aplicação que não usa mais núcleos (`api-cpu-bound`) |
| Recursos | 3 pods reservam 3 vezes o request | 1 pod, com request e limit maiores; reduz o que sobra (CPU da `api-io-bound`) |

## 8.7 Conclusões

1. **O HPA foi o mecanismo mais eficaz para a carga variável.** Ele escalou as duas
   aplicações limitadas por CPU sem interromper o serviço e reduziu a latência p95 no pico
   em 55% (`api-cpu-bound`) e 30% (`api-memory-bound`).
2. **O HPA depende de a métrica refletir o gargalo.** Na `api-io-bound`, o gargalo é o disco,
   e o HPA por CPU e memória não reagiu.
3. **O VPA corrige o dimensionamento, mas com custo.** Ele identificou corretamente que
   duas aplicações precisavam de mais CPU e que a `api-io-bound` precisava de menos. Em
   modo `Recreate` e com uma réplica, cada ajuste derrubou a aplicação por cerca de 20 s.
4. **O efeito do VPA depende da aplicação.** Mais CPU só ajudou a `api-memory-bound`;
   a `api-cpu-bound`, de processo único, não aproveitou o núcleo extra.
5. **HPA e VPA não devem atuar sobre as mesmas métricas ao mesmo tempo.** Uma combinação
   possível é usar o VPA em modo `Off` para descobrir os requests e o HPA para a escala.

As limitações estão em 8.3: as aplicações rodaram ao mesmo tempo, o gerador de carga
ficou na mesma VM e houve uma execução por cenário.
