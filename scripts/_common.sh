#!/usr/bin/env bash
# Shared helpers for the assistant-facing CPU start/stop wrappers.

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG="$ROOT/deployment/config/app.cloud.local.json"
MANAGE="$ROOT/deployment/scripts/cloud_manage.sh"

supports_pidfd() {
  local py="$1"
  [[ -x "$py" ]] && "$py" -I -B -c 'import os, signal; raise SystemExit(0 if hasattr(os,"pidfd_open") and hasattr(signal,"pidfd_send_signal") else 1)' >/dev/null 2>&1
}

choose_control_python() {
  local candidate
  for candidate in \
    "${CLOUD_CONTROL_PYTHON:-}" \
    "$ROOT/WavMark/.venv/bin/python" \
    "$ROOT/deployment/.venv/bin/python"; do
    if [[ -n "$candidate" && -x "$candidate" ]] && supports_pidfd "$candidate"; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  if [[ -n "${PY310_BIN:-}" ]] && supports_pidfd "$PY310_BIN"; then
    printf '%s\n' "$PY310_BIN"
    return 0
  fi
  return 1
}

configured_port() {
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["server"]["port"])' "$CONFIG"
}
