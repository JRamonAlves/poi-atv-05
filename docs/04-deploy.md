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
