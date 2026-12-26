#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
PY311="${PY311_BIN:-}"
PY310="${PY310_BIN:-}"
WHEELHOUSE="${WHEELHOUSE_DIR:-$ROOT/.wheelhouse}"
PORT=""
CORES=""
OFFLINE=0

usage() {
  cat >&2 <<'EOF'
usage: bash scripts/setup_cpu.sh [options]
  --py311 PATH        exact CPython 3.11.9 executable
  --py310 PATH        exact CPython 3.10.22 executable
  --wheelhouse DIR    downloaded/unpacked verified wheelhouse (default: .wheelhouse)
  --cores 2|4         CPU thread budget (default: 4 when >=4 cores, otherwise 2)
  --port N            loopback port (default: 8000, or existing configured port)
  --offline           never download Python or wheels; require local prerequisites
  -h, --help
EOF
}
while [[ $# -gt 0 ]]; do
  case "$1" in
    --py311) PY311="$2"; shift 2;;
    --py310) PY310="$2"; shift 2;;
    --wheelhouse) WHEELHOUSE="$2"; shift 2;;
    --cores) CORES="$2"; shift 2;;
    --port) PORT="$2"; shift 2;;
    --offline) OFFLINE=1; shift;;
    -h|--help) usage; exit 0;;
    *) echo "unknown argument: $1" >&2; usage; exit 2;;
  esac
done

if [[ "$(uname -s)" != "Linux" || "$(uname -m)" != "x86_64" ]]; then
  echo "setup_cpu: supported target is Ubuntu 22.04 x86_64 CPU (found $(uname -s) $(uname -m))" >&2
  exit 1
fi
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "setup_cpu: python3 is required for helper scripts (set PYTHON_BIN)" >&2
  exit 1
fi
"$PYTHON_BIN" - <<'PY' || exit 1
import sys
if sys.version_info < (3, 10):
    raise SystemExit("setup_cpu: helper scripts need Python >= 3.10 (python3 on Ubuntu 22.04 is 3.10)")
PY

if [[ -f /etc/os-release ]]; then
  . /etc/os-release
  echo "OS: ${PRETTY_NAME:-unknown}"
  if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "22.04" ]]; then
    echo "WARNING: verified target is Ubuntu 22.04 x86_64; continuing on ${PRETTY_NAME:-unknown}" >&2
  fi
fi

find_exact() {
  local version="$1" major="$2" path actual
  [[ -d "$ROOT/.pythons" ]] || return 1
  while IFS= read -r path; do
    [[ -x "$path" ]] || continue
    actual="$("$path" -I -B -c 'import sys; print(".".join(map(str, sys.version_info[:3])))' 2>/dev/null || true)"
    if [[ "$actual" == "$version" ]]; then
      printf '%s\n' "$path"
      return 0
    fi
  done < <(find "$ROOT/.pythons" -type f ! -path "*/.temp/*" -path "*/bin/python${major}*" ! -name '*-config' 2>/dev/null | sort)
  return 1
}
[[ -n "$PY311" ]] || PY311="$(find_exact 3.11.9 3.11 || true)"
[[ -n "$PY310" ]] || PY310="$(find_exact 3.10.22 3.10 || true)"
if [[ -z "$PY311" || -z "$PY310" ]]; then
  if [[ "$OFFLINE" == 1 ]]; then
    echo "setup_cpu: exact Python 3.11.9 and 3.10.22 are required; pass --py311/--py310 in --offline mode" >&2
    exit 1
  fi
  echo "Exact Python interpreters not found locally; invoking scripts/install_python.sh ..."
  bash "$ROOT/scripts/install_python.sh"
  [[ -n "$PY311" ]] || PY311="$(find_exact 3.11.9 3.11 || true)"
  [[ -n "$PY310" ]] || PY310="$(find_exact 3.10.22 3.10 || true)"
fi
if [[ -z "$PY311" || -z "$PY310" ]]; then
  echo "setup_cpu: could not locate exact CPython 3.11.9 and 3.10.22" >&2
  exit 1
fi
PY311="$(cd -- "$(dirname -- "$PY311")" && pwd)/$(basename -- "$PY311")"
PY310="$(cd -- "$(dirname -- "$PY310")" && pwd)/$(basename -- "$PY310")"

check_python() {
  local path="$1" want="$2" got
  if [[ ! -x "$path" ]]; then
    echo "setup_cpu: interpreter is not executable: $path" >&2
    exit 1
  fi
  got="$("$path" -I -B -c 'import sys; print(".".join(map(str, sys.version_info[:3])))')"
  if [[ "$got" != "$want" ]]; then
    echo "setup_cpu: $path is Python $got, expected exact $want" >&2
    exit 1
  fi
}
check_python "$PY311" 3.11.9
check_python "$PY310" 3.10.22
echo "Python interpreters: 3.11.9=$PY311; 3.10.22=$PY310"

if ! "$PYTHON_BIN" -B "$ROOT/scripts/install_weights.py" --root "$ROOT" --check-installed >/dev/null 2>&1; then
  echo "setup_cpu: model weights are missing or invalid. Run first:" >&2
  echo "  bash scripts/install_weights.sh /path/to/audio-protection-weights-v1.0.zip" >&2
  exit 1
fi
echo "Model weights: checksum verified"

# Resume an existing configuration's settings when rerun without explicit flags.
CONFIG="$ROOT/deployment/config/app.cloud.local.json"
if [[ -f "$CONFIG" ]]; then
  if [[ -z "$PORT" ]]; then
    PORT="$("$PYTHON_BIN" -c 'import json,sys; print(json.load(open(sys.argv[1]))["server"]["port"])' "$CONFIG")"
  fi
  if [[ -z "$CORES" ]]; then
    CORES="$("$PYTHON_BIN" -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("cloud",{}).get("cores", 4 if d["wavmark"]["threads"]==4 else 2))' "$CONFIG")"
  fi
fi
if [[ -z "$CORES" ]]; then
  CPU_COUNT="$(nproc 2>/dev/null || echo 2)"
  if [[ "$CPU_COUNT" -ge 4 ]]; then CORES=4; else CORES=2; fi
fi
if [[ -z "$PORT" ]]; then PORT=8000; fi
if [[ "$CORES" != "2" && "$CORES" != "4" ]]; then
  echo "setup_cpu: --cores must be 2 or 4" >&2
  exit 1
fi
if ! [[ "$PORT" =~ ^[0-9]+$ ]] || (( PORT < 1024 || PORT > 65535 )); then
  echo "setup_cpu: --port must be an integer in 1024..65535" >&2
  exit 1
fi

WHEELHOUSE="$("$PYTHON_BIN" -c 'import os,sys; print(os.path.abspath(os.path.expanduser(sys.argv[1])))' "$WHEELHOUSE")"
if [[ -f "$WHEELHOUSE/.complete" ]]; then
  (cd "$WHEELHOUSE" && sha256sum --check SHA256SUMS >/dev/null)
  echo "Wheelhouse: verified existing $WHEELHOUSE"
elif [[ -e "$WHEELHOUSE" ]]; then
  echo "setup_cpu: $WHEELHOUSE exists but is not a complete verified wheelhouse; archive/remove it explicitly" >&2
  exit 1
else
  if [[ "$OFFLINE" == 1 ]]; then
    echo "setup_cpu: wheelhouse missing in --offline mode; supply --wheelhouse /path/to/wheelhouse" >&2
    exit 1
  fi
  echo "Wheelhouse missing; building with scripts/prepare_wheelhouse.sh ..."
  bash "$ROOT/scripts/prepare_wheelhouse.sh" --py311 "$PY311" --py310 "$PY310" --output "$WHEELHOUSE"
fi

# Refuse an unrelated listener on the configured port; allow an already-running
# platform only when its health response identifies this application.
PORT_STATE="$("$PYTHON_BIN" - "$PORT" <<'PY'
import socket, sys, urllib.request
port = int(sys.argv[1])
s = socket.socket()
s.settimeout(0.5)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    s.bind(("127.0.0.1", port))
    print("free")
except OSError:
    print("busy")
finally:
    s.close()
PY
)"
if [[ "$PORT_STATE" == "busy" ]]; then
  if "$PYTHON_BIN" - "$PORT" <<'PY' >/dev/null 2>&1
import json, sys, urllib.request
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open(f"http://127.0.0.1:{sys.argv[1]}/api/health", timeout=1) as r:
    data = json.load(r)
if data.get("service") != "unified-audio-content-protection":
    raise SystemExit(1)
PY
  then
    echo "Port $PORT is serving an existing unified-audio-content-protection instance; preserving it."
  else
    echo "setup_cpu: 127.0.0.1:$PORT is already occupied by another process." >&2
    echo "Choose another port, for example: bash scripts/setup_cpu.sh --port 8001" >&2
    exit 1
  fi
fi

export CLOUD_CONTROL_PYTHON="$PY310"
MANAGE="$ROOT/deployment/scripts/cloud_manage.sh"

bash "$MANAGE" setup \
  --root "$ROOT" \
  --gateway-python "$PY311" \
  --apc-python "$PY311" \
  --wavmark-python "$PY310" \
  --wheelhouse "$WHEELHOUSE"
bash "$MANAGE" configure \
  --mode tunnel \
  --cores "$CORES" \
  --port "$PORT" \
  --paths-base "$ROOT/deployment" \
  --output "$CONFIG"
bash "$MANAGE" validate --config "$CONFIG"
bash "$MANAGE" init --config "$CONFIG"
bash "$MANAGE" validate --config "$CONFIG" --initialized

cat <<EOF

CPU environment is ready.
  config:      $CONFIG
  credentials: $ROOT/deployment/.runtime/local_credentials.txt (private; do not commit/share)
  next:        bash scripts/check_env.sh
  start:       bash scripts/start.sh
  smoke test:  bash scripts/smoke_test.sh
  stop:        bash scripts/stop.sh
EOF
