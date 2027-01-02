#!/usr/bin/env bash

set -euo pipefail

source "$(dirname "$0")/common.sh"

require_cluster

python3 "$ROOT/scripts/verify.py" telemetry
