#!/usr/bin/env bash
set -euo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

case "${1:-}" in
  -h|--help) echo "usage: bash scripts/stop.sh"; exit 0;;
  "") ;;
  *) echo "unknown argument: $1" >&2; exit 2;;
esac
if [[ ! -f "$CONFIG" ]]; then
  echo "stop: config missing ($CONFIG); nothing to stop" >&2
  exit 1
fi
if ! CONTROL="$(choose_control_python)"; then
  echo "stop: no pidfd-capable control Python found; refusing unsafe kill-by-PID." >&2
  echo "      If the server was started with --foreground, stop it with Ctrl+C in that terminal." >&2
  exit 1
fi
export CLOUD_CONTROL_PYTHON="$CONTROL"
bash "$MANAGE" stop --config "$CONFIG"
