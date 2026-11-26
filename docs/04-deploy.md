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
