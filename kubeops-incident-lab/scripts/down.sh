#!/usr/bin/env bash

set -euo pipefail

source "$(dirname "$0")/common.sh"

if [[ "${1:-}" != --yes ]]; then
  echo 'Deletes the disposable kubeops kind cluster and lab state. Run with --yes.' >&2
  exit 1
fi

echo 'Deleting the kubeops kind cluster...'
kind delete cluster --name kubeops

echo 'Removing local lab state...'
rm -rf -- "$STATE"

echo 'Kubeops lab successfully removed.'
