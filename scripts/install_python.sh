#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYROOT="$ROOT/.pythons"
UV_BIN="${UV_BIN:-$(command -v uv || true)}"

find_exact() {
  local version="$1" major="$2" path actual
  [[ -d "$PYROOT" ]] || return 1
  while IFS= read -r path; do
    [[ -x "$path" ]] || continue
    actual="$("$path" -I -B -c 'import sys; print(".".join(map(str, sys.version_info[:3])))' 2>/dev/null || true)"
    if [[ "$actual" == "$version" ]]; then
      printf '%s\n' "$path"
      return 0
    fi
  done < <(find "$PYROOT" -type f ! -path "*/.temp/*" -path "*/bin/python${major}*" ! -name '*-config' 2>/dev/null | sort)
  return 1
}

if [[ "$(uname -s)" != "Linux" || "$(uname -m)" != "x86_64" ]]; then
  echo "install_python: this release targets Ubuntu 22.04 x86_64 CPU (found $(uname -s) $(uname -m))" >&2
  exit 1
fi

PY311="$(find_exact 3.11.9 3.11 || true)"
PY310="$(find_exact 3.10.22 3.10 || true)"
if [[ -n "${PY311}" && -n "${PY310}" ]]; then
  echo "exact Pythons already available:"
  echo "PY311_BIN=$PY311"
  echo "PY310_BIN=$PY310"
  exit 0
fi

if [[ -z "$UV_BIN" || ! -x "$UV_BIN" ]]; then
  cat >&2 <<'EOF'
install_python: exact Python 3.11.9 and 3.10.22 were not found in .pythons.
Install uv (https://docs.astral.sh/uv/) in user space, then rerun:
  bash scripts/install_python.sh
Or build the two exact CPython patch versions with deployment/scripts/cloud_python_plan.py
(print-only build plan; requires independently verified python.org source SHA256).
Pass explicit interpreters to setup_cpu.sh with --py311 PATH and --py310 PATH.
Non-exact Python versions are rejected by this project.
EOF
  exit 1
fi

mkdir -p "$PYROOT"
echo "Installing fresh CPython 3.11.9 and 3.10.22 into $PYROOT (network download via uv)..."
# uv retries transient HTTP failures; these variables bound stalled requests, not total install time.
export UV_HTTP_TIMEOUT="${UV_HTTP_TIMEOUT:-120}"
export UV_HTTP_RETRIES="${UV_HTTP_RETRIES:-5}"
"$UV_BIN" python install --install-dir "$PYROOT" --no-bin 3.11.9 3.10.22

PY311="$(find_exact 3.11.9 3.11 || true)"
PY310="$(find_exact 3.10.22 3.10 || true)"
if [[ -z "$PY311" || -z "$PY310" ]]; then
  echo "install_python: exact interpreters still not found after uv install" >&2
  exit 1
fi
echo "exact Pythons ready:"
echo "PY311_BIN=$PY311"
echo "PY310_BIN=$PY310"
