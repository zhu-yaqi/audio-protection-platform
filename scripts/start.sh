#!/usr/bin/env bash
set -euo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/_common.sh"

FOREGROUND=0
case "${1:-}" in
  --foreground) FOREGROUND=1;;
  -h|--help) echo "usage: bash scripts/start.sh [--foreground]"; exit 0;;
  "") ;;
  *) echo "unknown argument: $1" >&2; exit 2;;
esac

if [[ ! -f "$CONFIG" ]]; then
  echo "start: config missing ($CONFIG); run bash scripts/setup_cpu.sh first" >&2
  exit 1
fi
if [[ ! -x "$ROOT/deployment/.venv/bin/python" ]]; then
  echo "start: environment missing; run bash scripts/setup_cpu.sh first" >&2
  exit 1
fi

if ! CONTROL="$(choose_control_python)"; then
  if [[ "$FOREGROUND" == 1 ]]; then
    CONTROL="$ROOT/deployment/.venv/bin/python"
    echo "Foreground mode: no pidfd control Python found; use Ctrl+C to stop this process."
    exec env CLOUD_CONTROL_PYTHON="$CONTROL" bash "$MANAGE" serve --config "$CONFIG"
  fi
  echo "start: background lifecycle needs a Python build with os.pidfd_open and signal.pidfd_send_signal." >&2
  echo "       No unsafe kill-by-PID fallback is used. You may run in the foreground instead:" >&2
  echo "       bash scripts/start.sh --foreground" >&2
  exit 1
fi

export CLOUD_CONTROL_PYTHON="$CONTROL"
PORT="$(configured_port)"
bash "$MANAGE" start --config "$CONFIG"

if ! "$CONTROL" - "$PORT" <<'PY'
import json, sys, time, urllib.request
port = int(sys.argv[1])
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
url = f"http://127.0.0.1:{port}/api/health"
deadline = time.monotonic() + 30
last = "no response"
while time.monotonic() < deadline:
    try:
        with opener.open(url, timeout=2) as response:
            data = json.load(response)
        if response.status == 200 and data.get("status") == "ok":
            print(f"gateway ready: http://127.0.0.1:{port}/")
            raise SystemExit(0)
        last = f"unexpected health payload: {data!r}"
    except Exception as exc:
        last = f"{type(exc).__name__}: {exc}"
    time.sleep(0.2)
print(f"start: health check timed out: {last}", file=sys.stderr)
raise SystemExit(1)
PY
then
  bash "$MANAGE" stop --config "$CONFIG" >/dev/null 2>&1 || true
  echo "start: gateway did not become healthy; inspect $ROOT/deployment/.runtime/logs/cloud-gateway.log" >&2
  exit 1
fi
echo "Login credentials are private in: $ROOT/deployment/.runtime/local_credentials.txt"
echo "Open in a local browser: http://127.0.0.1:$PORT/"
