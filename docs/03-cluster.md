# 3. Cluster Kubernetes com Minikube

Todos os comandos rodam na VM `vm-k8s-grupo-21`, como usuário `ubuntu`.

## Por que Minikube

- Exigido pelo enunciado.
- Cria um cluster completo (control plane e worker) em uma única VM, que é o que
  a atividade oferece. Um cluster `kubeadm` pediria várias VMs e configuração manual.
- Usa a mesma API e os mesmos manifestos de um cluster de produção.
- Limitação: tem um só nó e é voltado a desenvolvimento, sem alta disponibilidade.
  Se a VM cair, as três aplicações caem juntas.

## 3.1 Docker (driver do Minikube)

Com o driver `docker`, o nó do Kubernetes é um container dentro da VM.

```bash
sudo apt update
sudo apt install -y docker.io
sudo usermod -aG docker ubuntu
# sair e entrar de novo por SSH, para o grupo docker valer
docker run --rm hello-world
```

Resultado: `hello-world` rodou com sucesso, sem `sudo`.

## 3.2 kubectl e Minikube

```bash
# kubectl
curl -LO "https://dl.k8s.io/release/$(curl -Ls https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -m 0755 kubectl /usr/local/bin/kubectl && rm kubectl

# minikube
curl -LO https://github.com/kubernetes/minikube/releases/latest/download/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube && rm minikube-linux-amd64
```

Versões instaladas:

| Ferramenta | Versão |
|---|---|
| kubectl (cliente) | v1.37.3 (Kustomize v5.8.1) |
| minikube | v1.39.0 (commit 7a9f6a8) |
| Docker | 29.1.3 (pacote `docker.io` do Ubuntu 24.04) |

## 3.3 Portas

Com o driver Docker, um NodePort abre no IP do nó (`192.168.49.2`, rede interna do
Docker), não no IP da VM. Para o Load Balancer alcançar as aplicações, as portas
são publicadas na VM pelo `--ports` do `minikube start`. Isso só pode ser definido
na criação do cluster.

| Aplicação | NodePort (VM) | Porta no LB |
|---|---|---|
| `api-cpu-bound` | 30081 | 8081 |
| `api-io-bound` | 30082 | 8082 |
| `api-memory-bound` | 30083 | 8083 |

## 3.4 Criação do cluster

```bash
minikube start --driver=docker --cpus=4 --memory=6g \
  --ports=30081:30081,30082:30082,30083:30083
```

- `--cpus=4 --memory=6g`: limites do container `minikube`. Os 6 GB deixam cerca
  de 2 GB para o Ubuntu e o Docker.
- O `minikube start` cria o container `minikube`, sobe o control plane e o nó com
  `kubeadm` e configura o `kubectl` em `~/.kube/config`.

Verificação:

```console
$ kubectl get nodes -o wide
NAME       STATUS   ROLES           AGE     VERSION   INTERNAL-IP    EXTERNAL-IP   OS-IMAGE                         KERNEL-VERSION             CONTAINER-RUNTIME
minikube   Ready    control-plane   3m14s   v1.37.0   192.168.49.2   <none>        Debian GNU/Linux 12 (bookworm)   6.8.0-87-generic (amd64)   containerd://2.3.4

$ docker port minikube
22/tcp -> 127.0.0.1:32768
2376/tcp -> 127.0.0.1:32769
5000/tcp -> 127.0.0.1:32770
8443/tcp -> 127.0.0.1:32771
30081/tcp -> 0.0.0.0:30081
30081/tcp -> [::]:30081
30082/tcp -> 0.0.0.0:30082
30082/tcp -> [::]:30082
30083/tcp -> 0.0.0.0:30083
30083/tcp -> [::]:30083
32443/tcp -> 127.0.0.1:32772
```

- Nó `minikube` pronto, com Kubernetes v1.37.0 e runtime containerd.
- As portas internas (API server em 8443, SSH etc.) ficam só em `127.0.0.1`.
- As portas 30081 a 30083 ficam em `0.0.0.0`, acessíveis pelo IP da VM.

O nó usa **containerd**, não o Docker da VM: imagens construídas com
`docker build` na VM não aparecem no cluster. É preciso usar `minikube image build`
ou `minikube image load`.
