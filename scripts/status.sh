#!/usr/bin/env bash
set -euo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

case "${1:-}" in
  -h|--help) echo "usage: bash scripts/status.sh"; exit 0;;
  "") ;;
  *) echo "unknown argument: $1" >&2; exit 2;;
esac
if [[ ! -f "$CONFIG" ]]; then
  echo "status: config missing ($CONFIG); run bash scripts/setup_cpu.sh first" >&2
  exit 1
fi
if ! CONTROL="$(choose_control_python)"; then
  echo "status: no pidfd-capable control Python found; cannot verify managed process identity." >&2
  exit 1
fi
export CLOUD_CONTROL_PYTHON="$CONTROL"
set +e
bash "$MANAGE" status --config "$CONFIG"
MANAGED_RC=$?
set -e
PORT="$(configured_port)"
if "$CONTROL" - "$PORT" <<'PY'
import json, sys, urllib.request
try:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f"http://127.0.0.1:{sys.argv[1]}/api/health", timeout=2) as response:
        data = json.load(response)
    if response.status != 200 or data.get("status") != "ok":
        raise SystemExit(1)
    print(f"health: ok at http://127.0.0.1:{sys.argv[1]}/api/health")
except Exception:
    raise SystemExit(1)
PY
then
  if [[ "$MANAGED_RC" != 0 ]]; then
    echo "note: HTTP health is reachable, but it is not the managed PID recorded for this config (possibly a foreground instance)."
    exit 3
  fi
  exit 0
else
  echo "health: not reachable at http://127.0.0.1:$PORT/api/health"
  if [[ "$MANAGED_RC" != 0 ]]; then exit "$MANAGED_RC"; fi
  exit 1
fi
