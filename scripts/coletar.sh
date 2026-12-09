#!/usr/bin/env bash
# Amostra CPU, memória, réplicas, requests e recomendações do VPA a cada INTERVALO segundos.
# Uso: scripts/coletar.sh <pasta-de-saída>   (roda até receber SIGTERM)
set -u
OUT=$1; INTERVALO=${INTERVALO:-5}
mkdir -p "$OUT"
echo "ts,pod,cpu_m,mem_mi"                         > "$OUT/top.csv"
echo "ts,deployment,desejadas,prontas"             > "$OUT/replicas.csv"
echo "ts,pod,app,fase,cpu_request,mem_request"     > "$OUT/pods.csv"
echo "ts,hpa,atuais,desejadas,metricas"            > "$OUT/hpa.csv"
echo "ts,vpa,cpu_alvo,mem_alvo,cpu_min,mem_min,cpu_max,mem_max" > "$OUT/vpa.csv"
trap 'exit 0' TERM INT
while true; do
  ts=$(date +%s)
  kubectl top pods --no-headers 2>/dev/null | awk -v t="$ts" '{gsub("m","",$2); gsub("Mi","",$3); print t","$1","$2","$3}' >> "$OUT/top.csv"
  kubectl get deploy --no-headers -o custom-columns=N:.metadata.name,D:.spec.replicas,R:.status.readyReplicas 2>/dev/null \
    | awk -v t="$ts" '{r=($3=="<none>")?0:$3; print t","$1","$2","r}' >> "$OUT/replicas.csv"
  kubectl get pods --no-headers -o custom-columns=N:.metadata.name,A:.metadata.labels.app,F:.status.phase,C:.spec.containers[0].resources.requests.cpu,M:.spec.containers[0].resources.requests.memory 2>/dev/null \
    | awk -v t="$ts" '{print t","$1","$2","$3","$4","$5}' >> "$OUT/pods.csv"
  kubectl get hpa --no-headers -o custom-columns=N:.metadata.name,A:.status.currentReplicas,D:.status.desiredReplicas 2>/dev/null \
    | while read -r n a d; do
        m=$(kubectl get hpa "$n" -o jsonpath='{range .status.currentMetrics[*]}{.resource.name}={.resource.current.averageUtilization}% {end}' 2>/dev/null)
        echo "$ts,$n,$a,$d,$m"
      done >> "$OUT/hpa.csv"
  kubectl get vpa -o jsonpath='{range .items[*]}{.metadata.name},{.status.recommendation.containerRecommendations[0].target.cpu},{.status.recommendation.containerRecommendations[0].target.memory},{.status.recommendation.containerRecommendations[0].lowerBound.cpu},{.status.recommendation.containerRecommendations[0].lowerBound.memory},{.status.recommendation.containerRecommendations[0].upperBound.cpu},{.status.recommendation.containerRecommendations[0].upperBound.memory}{"\n"}{end}' 2>/dev/null \
    | awk -v t="$ts" 'NF{print t","$0}' >> "$OUT/vpa.csv"
  sleep "$INTERVALO"
done
