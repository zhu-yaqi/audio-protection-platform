#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "install_weights: python3 not found (set PYTHON_BIN to a Python 3 executable)" >&2
  exit 1
fi

case "${1:-}" in
  -h|--help)
    echo "usage: bash scripts/install_weights.sh [ARCHIVE] | --check-installed" >&2
    exit 0
    ;;
  --check-installed)
    exec "$PYTHON_BIN" -B "$ROOT/scripts/install_weights.py" --root "$ROOT" --check-installed
    ;;
esac

ARCHIVE="${1:-${WEIGHTS_ARCHIVE:-}}"
if [[ -z "$ARCHIVE" ]]; then
  for candidate in \
    "$ROOT/audio-protection-weights-v1.0.zip" \
    "$(dirname -- "$ROOT")/audio-protection-weights-v1.0.zip" \
    "$PWD/audio-protection-weights-v1.0.zip"; do
    if [[ -f "$candidate" ]]; then
      ARCHIVE="$candidate"
      break
    fi
  done
fi
if [[ -z "$ARCHIVE" || ! -f "$ARCHIVE" ]]; then
  echo "install_weights: weights archive not found." >&2
  echo "Usage: bash scripts/install_weights.sh /path/to/audio-protection-weights-v1.0.zip" >&2
  exit 1
fi
exec "$PYTHON_BIN" -B "$ROOT/scripts/install_weights.py" --root "$ROOT" --archive "$ARCHIVE"
