#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT/deployment/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  echo "smoke_test: environment missing; run bash scripts/setup_cpu.sh first" >&2
  exit 1
fi
RUNTIME="$ROOT/deployment/.runtime"
mkdir -p -m 700 "$RUNTIME/smoke-reports"
OUT="${1:-$RUNTIME/smoke-reports/smoke-$(date -u +%Y%m%dT%H%M%SZ)-$$.json}"
exec "$PYTHON" -B "$ROOT/scripts/smoke_test.py" \
  --config "$ROOT/deployment/config/app.cloud.local.json" --output "$OUT"
