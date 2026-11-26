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
