#!/usr/bin/env bash
# User-space cloud tooling only: no sudo, package downloads, Nginx or public bind.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CONTROL_PYTHON="${CLOUD_CONTROL_PYTHON:-python3}"
if [[ $# -lt 1 ]]; then
  printf '%s\n' 'usage: cloud_manage.sh {setup|configure|validate|init|start|stop|status|serve|python-plan} [arguments]' >&2
  exit 2
fi
ACTION="$1"
shift
case "$ACTION" in
  setup|configure|validate|init)
    exec "$CONTROL_PYTHON" -E -s -B "$SCRIPT_DIR/cloud_${ACTION}.py" "$@"
    ;;
  start|stop|status|serve)
    exec "$CONTROL_PYTHON" -E -s -B "$SCRIPT_DIR/cloud_run.py" "$ACTION" "$@"
    ;;
  python-plan)
    exec "$CONTROL_PYTHON" -E -s -B "$SCRIPT_DIR/cloud_python_plan.py" "$@"
    ;;
  *)
    printf '%s\n' 'unknown cloud action; see cloud_manage.sh usage' >&2
    exit 2
    ;;
esac
