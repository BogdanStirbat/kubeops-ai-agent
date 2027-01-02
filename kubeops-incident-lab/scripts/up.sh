#!/usr/bin/env bash

source "$(dirname "$0")/common.sh"

for cmd in docker kind kubectl mvn python3; do
  if ! command -v "$cmd" >/dev/null; then
    echo "Missing $cmd" >&2
    exit 1
  fi
done

if [[ -f "$STATE/active" ]]; then
  echo 'Restore active incident first.' >&2
  exit 1
fi

"$ROOT/scripts/build.sh"

if ! kind get clusters | grep -Fxq kubeops; then
  kind create cluster \
    --config "$ROOT/kind/cluster.yaml" \
    --wait 180s
fi

# Enforce the dedicated worker taint even if kind's kubeadm defaults change.
k taint nodes \
  -l lab-role=pressure \
  lab.node-pressure=true:NoSchedule \
  --overwrite

for service in order-service inventory-service payment-service; do
  kind load docker-image "kubeops/$service:0.1.0" --name kubeops
done

k apply -f "$ROOT/k8s-manifests/namespaces.yaml"
require_cluster

k -n observability create configmap prometheus-config \
  --from-file=prometheus.yml="$ROOT/k8s-manifests/observability/prometheus.yml" \
  --from-file=rules.yml="$ROOT/k8s-manifests/observability/rules.yml" \
  --dry-run=client \
  -o yaml |
  k apply -f -

for file in "$ROOT"/k8s-manifests/observability/*.yaml; do
  k apply -f "$file"
done

for app in prometheus kube-state-metrics jaeger; do
  k -n observability rollout status "deployment/$app" --timeout=240s
done

k apply -f "$ROOT/k8s-manifests/shop/postgres.yaml"
k -n shop rollout status deploy/postgres --timeout=240s

for app in inventory-service payment-service order-service pressure-canary; do
  k apply -f "$ROOT/k8s-manifests/shop/$app.yaml"
done

for app in inventory-service payment-service order-service pressure-canary; do
  k -n shop rollout status "deployment/$app" --timeout=240s
done

k -n shop create configmap load-generator \
  --from-file=load.py="$ROOT/load-generator/load.py" \
  --dry-run=client \
  -o yaml |
  k apply -f -

k apply -f "$ROOT/k8s-manifests/shop/load-generator.yaml"
k -n shop rollout status deployment/load-generator --timeout=180s

"$ROOT/scripts/smoke.sh"
"$ROOT/scripts/telemetry-smoke.sh"
