#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONTEXT=kind-kubeops
STATE="$ROOT/.lab-state"

k() {
  kubectl --context "$CONTEXT" "$@";
}

require_cluster() {
  k get namespace shop >/dev/null

  if ! k get nodes -l lab-role=application -o name | grep -q '^node/'; then
    echo 'Not the kubeops lab cluster' >&2
    exit 1
  fi

  if ! k get nodes -l lab-role=pressure -o name | grep -q '^node/'; then
    echo 'Missing dedicated pressure worker' >&2
    exit 1
  fi
}
