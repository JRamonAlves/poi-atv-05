# 4. Deploy das aplicações

## 4.1 Código na VM

O repositório é privado. Na VM, o login usa o fluxo de dispositivo do `gh`, com o
código confirmado no navegador de outra máquina:

```bash
sudo apt install -y gh
gh auth login   # GitHub.com -> HTTPS -> Login with a web browser
gh repo clone JRamonAlves/poi-atv-05
```

O token dá acesso à conta inteira; rodar `gh auth logout` ao fim da atividade.

## 4.2 Imagens

O nó do Minikube usa containerd, então as imagens são construídas direto no
cluster com `minikube image build`. Não é preciso registry.

### NestJS (`api-memory-bound` e `api-io-bound`)

As duas usam o mesmo Dockerfile, de três etapas:

1. **deps:** `bun install --production` (o projeto usa `bun.lock`).
2. **build:** instala tudo e compila o TypeScript com `bun run build`.
3. **final:** `node:24-slim` só com `node_modules` de produção e `dist/`, rodando
   `node dist/main.js`, como o `start:prod` do projeto.

O compilador e as dependências de desenvolvimento ficam fora da imagem final.

```bash
cd ~/poi-atv-05
minikube image build -t api-memory-bound:1.0 apps/api-memory-bound
minikube image ls | grep api-
```

Resultado: `docker.io/library/api-memory-bound:1.0` disponível no cluster.

### Demais imagens

A `api-io-bound` usa uma cópia do Dockerfile da `api-memory-bound`; a
`api-cpu-bound` já tinha o seu (`python:3.14-slim` com uvicorn na porta 8000).

```bash
cp apps/api-memory-bound/Dockerfile apps/api-memory-bound/.dockerignore apps/api-io-bound/
minikube image build -t api-io-bound:1.0 apps/api-io-bound
minikube image build -t api-cpu-bound:1.0 apps/api-cpu-bound
minikube image ls | grep api-
```

| Imagem | Origem | Porta |
|---|---|---|
| `api-cpu-bound:1.0` | `apps/api-cpu-bound/Dockerfile` | 8000 |
| `api-io-bound:1.0` | `apps/api-io-bound/Dockerfile` | 3000 |
| `api-memory-bound:1.0` | `apps/api-memory-bound/Dockerfile` | 3000 |

Como a tag não é `latest`, o padrão do Kubernetes é `imagePullPolicy: IfNotPresent`,
e ele usa a imagem local sem tentar baixá-la.

## 4.3 Escolha dos workloads

As três aplicações usam **Deployment**.

| Aplicação | Workload | Justificativa |
|---|---|---|
| `api-cpu-bound` | Deployment | Sem estado: calcula e responde |
| `api-memory-bound` | Deployment | Sem estado: a memória alocada é liberada após a requisição |
| `api-io-bound` | Deployment | Os arquivos gravados são só efeito da carga; nenhuma requisição os lê depois |

O Deployment mantém o número desejado de réplicas, recria pods que falham e faz
atualizações graduais (rolling update). Nenhuma das aplicações precisa do que um
StatefulSet acrescenta: nome fixo por réplica e volume próprio que sobrevive à troca do pod.

Alternativa considerada: StatefulSet para a `api-io-bound`, que grava em disco.
Foi descartada porque perder esses arquivos quando o pod é recriado não afeta o
funcionamento da aplicação.

## 4.4 `api-cpu-bound`

Manifestos: [`k8s/api-cpu-bound/deployment.yaml`](../k8s/api-cpu-bound/deployment.yaml) (configuração)
e [`k8s/api-cpu-bound/service.yaml`](../k8s/api-cpu-bound/service.yaml) (exposição).

- **Deployment, 1 réplica:** suficiente para o estudo. Com 2, haveria dois cálculos
  em paralelo (o uvicorn usa um núcleo por processo) e tolerância à queda de um pod.
- **Recursos:** pede 500m de CPU e 256 MiB e é limitado a 1 CPU e 1 GiB. Um `limit`
  alto, que estoura a memória, mata só esse pod, que é reiniciado.
- **`readinessProbe` em `/docs`:** o Service só envia tráfego quando a API responde.
- **Service NodePort 30081:** a porta publicada na VM pelo `minikube start`.

```bash
kubectl apply -f k8s/api-cpu-bound/
kubectl rollout status deployment/api-cpu-bound
kubectl get pods -l app=api-cpu-bound
kubectl get svc api-cpu-bound
curl "http://localhost:30081/primes/count?limit=1000000"
```

```console
$ kubectl get svc api-cpu-bound
NAME            TYPE       CLUSTER-IP      EXTERNAL-IP   PORT(S)          AGE
api-cpu-bound   NodePort   10.104.142.86   <none>        8000:30081/TCP   1s
```

Um `curl` logo após o `apply` recebeu `Connection reset by peer`: o pod ainda
estava `Pending`, e o Service não tinha para onde enviar a requisição. Depois do
`rollout status`, a API respondeu na VM.

## 4.5 `api-memory-bound`

Manifestos: [`k8s/api-memory-bound/deployment.yaml`](../k8s/api-memory-bound/deployment.yaml) (configuração)
e [`k8s/api-memory-bound/service.yaml`](../k8s/api-memory-bound/service.yaml) (exposição).

- **Deployment, 1 réplica, porta 3000 (NestJS), NodePort 30083.**
- **`readinessProbe` TCP:** a aplicação não tem rota de saúde. Basta a porta aceitar conexão.
- **Limite de 1 GiB:** `valor=29` (512 MiB) cabe. `valor=30` (1 GiB) excede o limite, e o
  kernel mata o container (`OOMKilled`), que o Kubernetes reinicia sem afetar o resto do nó.

```bash
kubectl apply -f k8s/api-memory-bound/
kubectl rollout status deployment/api-memory-bound
curl "http://localhost:30083/memory?valor=24"
```

Resultado: rollout concluído e a API respondendo na VM.

## 4.6 `api-io-bound`

Manifestos: [`k8s/api-io-bound/deployment.yaml`](../k8s/api-io-bound/deployment.yaml) (configuração)
e [`k8s/api-io-bound/service.yaml`](../k8s/api-io-bound/service.yaml) (exposição).

- **Deployment, 1 réplica, porta 3000, NodePort 30082, probe TCP.**
- **`FILE_OUTPUT_DIR=/data`** num volume **`emptyDir`**: uma pasta no disco do nó que vive
  enquanto o pod existir. Os arquivos somem se o pod for recriado, o que é coerente
  com a escolha de Deployment (seção 4.3). Fora de um volume, a escrita iria para a camada
  gravável do container (overlay), menos representativa de um disco real.
- **`sizeLimit: 2Gi`:** o disco da VM tem só 17 GB livres. Passando de 2 GiB, o
  kubelet remove o pod e o Deployment cria outro, com a pasta vazia.
- **Limite de memória de 512 MiB:** a aplicação escreve em blocos de 64 KiB e usa pouca memória.

```bash
kubectl apply -f k8s/api-io-bound/
kubectl rollout status deployment/api-io-bound
curl -X POST "http://localhost:30082/write?valor=20"
```

Resultado: rollout concluído e a API respondendo na VM.

## 4.7 Resumo

| Aplicação | Workload | Réplicas | Porta do container | NodePort |
|---|---|---|---|---|
| `api-cpu-bound` | Deployment | 1 | 8000 | 30081 |
| `api-io-bound` | Deployment | 1 | 3000 | 30082 |
| `api-memory-bound` | Deployment | 1 | 3000 | 30083 |

## 4.8 Separação dos manifestos

No início, cada aplicação tinha um único arquivo com o Deployment e o Service. Depois
eles foram separados em `deployment.yaml` (configuração) e `service.yaml` (exposição):

```bash
for app in api-cpu-bound api-io-bound api-memory-bound; do
  mkdir -p k8s/$app
  awk -v d=k8s/$app/deployment.yaml -v s=k8s/$app/service.yaml \
    'BEGIN{f=d} /^---$/{f=s; next} {print > f}' k8s/$app.yaml
  git rm -q k8s/$app.yaml
done
kubectl apply -R -f k8s/
```

Os seis objetos ficaram `unchanged`: a separação não alterou o cluster.

Para aplicar tudo de uma vez: `kubectl apply -R -f k8s/`.

## 4.9 Imagens no Docker Hub

As imagens foram publicadas no Docker Hub, e os Deployments passaram a usá-las.

```bash
docker login -u jramonalves        # com um token de acesso (Read & Write)
for app in api-cpu-bound api-io-bound api-memory-bound; do
  docker build -t jramonalves/$app:1.0 apps/$app
  docker push jramonalves/$app:1.0
done

for app in api-cpu-bound api-io-bound api-memory-bound; do
  sed -i "s|image: $app:1.0|image: jramonalves/$app:1.0|" k8s/$app/deployment.yaml
done
kubectl apply -R -f k8s/
```

| Aplicação | Imagem |
|---|---|
| `api-cpu-bound` | [`jramonalves/api-cpu-bound:1.0`](https://hub.docker.com/r/jramonalves/api-cpu-bound) |
| `api-io-bound` | [`jramonalves/api-io-bound:1.0`](https://hub.docker.com/r/jramonalves/api-io-bound) |
| `api-memory-bound` | [`jramonalves/api-memory-bound:1.0`](https://hub.docker.com/r/jramonalves/api-memory-bound) |

O `apply` marcou os três Deployments como `configured`, e os Services como
`unchanged`. Cada rollout substituiu o pod antigo por um novo, que baixou a imagem
do Docker Hub.
