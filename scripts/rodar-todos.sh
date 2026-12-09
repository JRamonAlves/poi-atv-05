#!/usr/bin/env bash
# Roda os três cenários em sequência (cerca de 27 min).
set -euo pipefail
cd "$(dirname "$0")/.."
scripts/experimento.sh 0-base
scripts/experimento.sh 1-hpa autoscaling/hpa/hpa.yaml
scripts/experimento.sh 2-vpa autoscaling/vpa/vpa.yaml
kubectl delete hpa,vpa --all --ignore-not-found >/dev/null 2>&1 || true
echo "Cenários concluídos. Rode: git add resultados && git commit -m 'Adiciona resultados dos experimentos' && git push"
