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
