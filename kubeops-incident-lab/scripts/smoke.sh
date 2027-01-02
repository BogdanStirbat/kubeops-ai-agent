#!/usr/bin/env bash

set -euo pipefail

source "$(dirname "$0")/common.sh"

require_cluster

DEPLOYMENTS=(
  postgres
  order-service
  inventory-service
  payment-service
  load-generator
)

for app in "${DEPLOYMENTS[@]}"; do
  k -n shop rollout status "deployment/$app" --timeout=180s
done

python3 "$ROOT/scripts/verify.py" healthy
