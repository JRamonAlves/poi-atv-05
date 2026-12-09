#!/usr/bin/env bash
# Roda um cenário: restaura o estado inicial, aplica a política, gera carga e coleta métricas.
# Uso: scripts/experimento.sh <nome> [manifesto-da-política]
set -euo pipefail
cd "$(dirname "$0")/.."
NOME=$1; POLITICA=${2:-}
OUT=resultados/$NOME
APPS="api-cpu-bound api-io-bound api-memory-bound"
rm -rf "$OUT"; mkdir -p "$OUT"
log() { echo "[$(date +%H:%M:%S)] $NOME: $*" | tee -a "$OUT/log.txt"; }

log "restaurando o estado inicial"
kubectl delete hpa --all --ignore-not-found >/dev/null
kubectl delete vpa --all --ignore-not-found >/dev/null 2>&1 || true
kubectl apply -R -f k8s/ >/dev/null
for a in $APPS; do kubectl scale deploy "$a" --replicas=1 >/dev/null; done
kubectl rollout restart deploy $APPS >/dev/null
for a in $APPS; do kubectl rollout status deploy "$a" --timeout=180s >/dev/null; done

if [ -n "$POLITICA" ]; then
  log "aplicando $POLITICA"
  kubectl apply -f "$POLITICA" | tee -a "$OUT/log.txt"
  cp "$POLITICA" "$OUT/"
fi
log "aquecimento de 30 s"; sleep 30

scripts/coletar.sh "$OUT" & COLETOR=$!
log "carga iniciada"
docker run --rm --network host -u "$(id -u):$(id -g)" -v "$PWD:/work" -w /work grafana/k6:latest \
  run --quiet --out "csv=$OUT/k6.csv.gz" --summary-export "$OUT/k6-resumo.json" loadtest/carga.js \
  > "$OUT/k6-saida.txt" 2>&1 || log "k6 terminou com erro (veja k6-saida.txt)"
log "carga encerrada; observando a volta por 60 s"; sleep 60
kill "$COLETOR"; wait "$COLETOR" 2>/dev/null || true

kubectl get hpa,vpa -o wide > "$OUT/final-autoscalers.txt" 2>&1 || true
kubectl describe hpa > "$OUT/final-hpa-describe.txt" 2>&1 || true
kubectl describe vpa > "$OUT/final-vpa-describe.txt" 2>&1 || true
kubectl get events --sort-by=.lastTimestamp > "$OUT/eventos.txt" 2>&1 || true
log "concluído"
