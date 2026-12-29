#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../sample-shop-app"

mvn -B verify

for service in order-service inventory-service payment-service; do
  docker build \
    --build-arg SERVICE="$service" \
    -t "kubeops/$service:0.1.0" \
    .
done