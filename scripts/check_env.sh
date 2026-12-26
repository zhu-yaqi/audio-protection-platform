#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
CONFIG="$ROOT/deployment/config/app.cloud.local.json"
FAIL=0

say() { printf '%s\n' "$*"; }
warn() { printf 'WARN: %s\n' "$*" >&2; }
fail() { printf 'FAIL: %s\n' "$*" >&2; FAIL=1; }

if [[ "$(uname -s)" != "Linux" || "$(uname -m)" != "x86_64" ]]; then
  fail "expected Linux x86_64 (found $(uname -s) $(uname -m))"
else
  say "OK  platform: $(uname -s) $(uname -m)"
fi
if [[ -f /etc/os-release ]]; then
  say "INFO OS: $(. /etc/os-release && printf '%s' "${PRETTY_NAME:-unknown}")"
fi

find_exact() {
  local version="$1" major="$2" path actual
  [[ -d "$ROOT/.pythons" ]] || return 1
  while IFS= read -r path; do
    [[ -x "$path" ]] || continue
    actual="$("$path" -I -B -c 'import sys; print(".".join(map(str, sys.version_info[:3])))' 2>/dev/null || true)"
    if [[ "$actual" == "$version" ]]; then printf '%s\n' "$path"; return 0; fi
  done < <(find "$ROOT/.pythons" -type f ! -path "*/.temp/*" -path "*/bin/python${major}*" ! -name '*-config' 2>/dev/null | sort)
  return 1
}
PY311="${PY311_BIN:-$(find_exact 3.11.9 3.11 || true)}"
PY310="${PY310_BIN:-$(find_exact 3.10.22 3.10 || true)}"
if [[ -n "$PY311" ]]; then say "OK  Python 3.11.9: $PY311"; else warn "exact Python 3.11.9 not found in .pythons/PY311_BIN"; fi
if [[ -n "$PY310" ]]; then say "OK  Python 3.10.22: $PY310"; else warn "exact Python 3.10.22 not found in .pythons/PY310_BIN"; fi

if "$PYTHON_BIN" -B "$ROOT/scripts/install_weights.py" --root "$ROOT" --check-installed; then
  say "OK  model weights verified"
else
  fail "model weights missing or checksum mismatch (run scripts/install_weights.sh)"
fi

CONTROL="${CLOUD_CONTROL_PYTHON:-}"
if [[ -z "$CONTROL" ]]; then
  if [[ -x "$ROOT/WavMark/.venv/bin/python" ]]; then CONTROL="$ROOT/WavMark/.venv/bin/python"
  elif [[ -n "$PY310" ]]; then CONTROL="$PY310"
  else CONTROL="$PYTHON_BIN"
  fi
fi
if [[ -x "$CONTROL" ]]; then
  if "$CONTROL" -I -B -c 'import os, signal; assert hasattr(os,"pidfd_open") and hasattr(signal,"pidfd_send_signal")' >/dev/null 2>&1; then
    say "OK  control Python supports pidfd lifecycle: $CONTROL"
  else
    warn "control Python lacks os.pidfd_open/pidfd_send_signal; cloud_manage start/stop will refuse (serve still works in foreground)"
  fi
fi

if [[ -f "$CONFIG" ]]; then
  say "OK  config: $CONFIG"
  if "$CONTROL" -E -s -B "$ROOT/deployment/scripts/cloud_validate.py" --config "$CONFIG" --initialized; then
    say "OK  full environment validation passed"
  else
    fail "full environment validation failed"
  fi
  PORT="$("$PYTHON_BIN" -c 'import json,sys; print(json.load(open(sys.argv[1]))["server"]["port"])' "$CONFIG" 2>/dev/null || echo 8000)"
  if "$PYTHON_BIN" - "$PORT" <<'PY'
import json, sys, urllib.request
try:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f"http://127.0.0.1:{sys.argv[1]}/api/health", timeout=1) as response:
        data = json.load(response)
    if response.status != 200 or data.get("status") != "ok":
        raise SystemExit(1)
except Exception:
    raise SystemExit(1)
PY
  then
    say "OK  gateway health: http://127.0.0.1:$PORT/api/health"
  else
    say "INFO gateway is not currently answering on http://127.0.0.1:$PORT (run scripts/start.sh)"
  fi
else
  fail "config missing: $CONFIG (run scripts/setup_cpu.sh first)"
fi

if [[ -z "${FFMPEG_BIN:-}" ]] && command -v ffmpeg >/dev/null 2>&1; then
  say "OK  optional ffmpeg: $(command -v ffmpeg)"
else
  warn "ffmpeg not found in PATH; WAV/PCM16 path is supported, compressed formats depend on codec libraries"
fi
if (set +o pipefail; ldconfig -p 2>/dev/null | grep -q 'libsndfile\.so'); then
  say "OK  system libsndfile present"
else
  warn "system libsndfile not detected; pip soundfile wheels may bundle their own library"
fi

if [[ "$FAIL" != 0 ]]; then
  say "Environment check FAILED"
  exit 1
fi
say "Environment check PASSED"
