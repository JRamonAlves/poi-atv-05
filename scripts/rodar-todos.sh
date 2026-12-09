#!/usr/bin/env bash
# Roda os cinco cenários em sequência (cerca de 45 min).
set -euo pipefail
cd "$(dirname "$0")/.."
scripts/experimento.sh 0-base
scripts/experimento.sh 1-h1-conservadora autoscaling/hpa/h1-conservadora.yaml
scripts/experimento.sh 2-h2-agressiva    autoscaling/hpa/h2-agressiva.yaml
scripts/experimento.sh 3-v1-recomendacao autoscaling/vpa/v1-recomendacao.yaml
scripts/experimento.sh 4-v2-recreate     autoscaling/vpa/v2-recreate.yaml
kubectl delete hpa,vpa --all --ignore-not-found >/dev/null 2>&1 || true
echo "Todos os cenários concluídos. Rode: git add resultados && git commit -m 'Resultados' && git push"
