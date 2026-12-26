#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT="${WHEELHOUSE_DIR:-$ROOT/.wheelhouse}"
PY311="${PY311_BIN:-}"
PY310="${PY310_BIN:-}"

usage() {
  cat >&2 <<'EOF'
usage: bash scripts/prepare_wheelhouse.sh [--py311 PATH] [--py310 PATH] [--output DIR]
Build a trusted offline wheelhouse for the exact Python versions in the cloud locks.
Needs network access to PyPI and the PyTorch CPU index, plus gcc/make for building PESQ.
EOF
}
while [[ $# -gt 0 ]]; do
  case "$1" in
    --py311) PY311="$2"; shift 2;;
    --py310) PY310="$2"; shift 2;;
    --output) OUTPUT="$2"; shift 2;;
    -h|--help) usage; exit 0;;
    *) echo "unknown argument: $1" >&2; usage; exit 2;;
  esac
done

find_exact() {
  local version="$1" major="$2" path actual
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
  echo "prepare_wheelhouse: pass --py311/--py310 or run bash scripts/install_python.sh first" >&2
  exit 1
fi
PY311="$(cd -- "$(dirname -- "$PY311")" && pwd)/$(basename -- "$PY311")"
PY310="$(cd -- "$(dirname -- "$PY310")" && pwd)/$(basename -- "$PY310")"

verify_version() {
  local path="$1" want="$2" got
  got="$("$path" -I -B -c 'import sys; print(".".join(map(str, sys.version_info[:3])))')"
  if [[ "$got" != "$want" ]]; then
    echo "prepare_wheelhouse: $path is Python $got, expected $want" >&2
    exit 1
  fi
}
verify_version "$PY311" 3.11.9
verify_version "$PY310" 3.10.22

OUTPUT="$(python3 -c 'import os,sys; print(os.path.abspath(os.path.expanduser(sys.argv[1])))' "$OUTPUT")"
if [[ -e "$OUTPUT" ]]; then
  if [[ -f "$OUTPUT/.complete" && -f "$OUTPUT/SHA256SUMS" ]]; then
    (cd "$OUTPUT" && sha256sum --check SHA256SUMS >/dev/null)
    echo "wheelhouse already complete and verified: $OUTPUT"
    exit 0
  fi
  echo "prepare_wheelhouse: $OUTPUT exists but is not a complete wheelhouse; archive/remove it explicitly" >&2
  exit 1
fi

TMP="$(mktemp -d "$ROOT/.wheelhouse.tmp.XXXXXX")"
SUCCESS=0
cleanup() {
  if [[ "$SUCCESS" != 1 && -n "${TMP:-}" && -d "$TMP" ]]; then
    rm -rf -- "$TMP"
  fi
}
trap cleanup EXIT
WHEELS="$TMP/wheels"
BUILD="$TMP/build"
mkdir -p "$WHEELS" "$BUILD/src" "$BUILD/tools"
echo "Preparing offline wheelhouse in $TMP (network downloads may take several minutes)..."
  echo "[1/6] downloading locked gateway and APC wheels (cp311)"
  "$PY311" -I -B -m pip download --disable-pip-version-check --only-binary=:all: --no-deps \
    --dest "$WHEELS" -r "$ROOT/deployment/requirements/cloud-gateway.lock.txt"
  "$PY311" -I -B -m pip download --disable-pip-version-check --only-binary=:all: --no-deps \
    --dest "$WHEELS" -r "$ROOT/deployment/requirements/cloud-apc.lock.txt"

  echo "[2/6] downloading locked WavMark wheels except torch/torchaudio/pesq (cp310)"
  "$PY310" -I -B - "$ROOT/deployment/requirements/cloud-wavmark.lock.txt" "$TMP/wm-other.txt" <<'PY'
from pathlib import Path
import sys
src, dst = (Path(arg) for arg in sys.argv[1:3])
skip = {"torch", "torchaudio", "pesq"}
lines = []
for raw in src.read_text(encoding="utf-8").splitlines():
    line = raw.strip()
    if not line or line.startswith("#"):
        continue
    name = line.split("==", 1)[0].replace("_", "-").lower()
    if name not in skip:
        lines.append(line)
dst.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
  "$PY310" -I -B -m pip download --disable-pip-version-check --only-binary=:all: --no-deps \
    --dest "$WHEELS" -r "$TMP/wm-other.txt"
  if [[ -n "${PYTORCH_CPU_FIND_LINKS:-}" ]]; then
    "$PY310" -I -B -m pip download --disable-pip-version-check --only-binary=:all: --no-deps \
      --no-index --find-links "$PYTORCH_CPU_FIND_LINKS" --dest "$WHEELS" \
      "torch==2.5.1+cpu" "torchaudio==2.5.1+cpu"
  else
    "$PY310" -I -B -m pip download --disable-pip-version-check --only-binary=:all: --no-deps \
      --index-url "${PYTORCH_CPU_INDEX_URL:-https://download.pytorch.org/whl/cpu}" --dest "$WHEELS" \
      "torch==2.5.1+cpu" "torchaudio==2.5.1+cpu"
  fi

  echo "[3/6] installing pinned build tools in temporary builder environments"
  "$PY311" -I -B -m venv "$BUILD/b311"
  "$BUILD/b311/bin/python" -I -B -m pip install --disable-pip-version-check --no-cache-dir \
    "setuptools==84.2.1" "wheel==0.48.0"
  "$PY310" -I -B -m venv "$BUILD/b310"
  "$BUILD/b310/bin/python" -I -B -m pip install --disable-pip-version-check --no-cache-dir \
    "setuptools==84.2.1" "wheel==0.48.0" "hatchling==1.27.0"

  echo "[4/6] building local apcaw and wavmark wheels from bundled upstream sources"
  cp -a "$ROOT/APC/upstream/apcaw-python" "$BUILD/apcaw-src"
  cp -a "$ROOT/WavMark/upstream/wavmark" "$BUILD/wavmark-src"
  "$BUILD/b311/bin/python" -I -B -m pip wheel --disable-pip-version-check --no-deps \
    --no-build-isolation --wheel-dir "$WHEELS" "$BUILD/apcaw-src"
  "$BUILD/b310/bin/python" -I -B -m pip wheel --disable-pip-version-check --no-deps \
    --no-build-isolation --wheel-dir "$WHEELS" "$BUILD/wavmark-src"

  echo "[5/6] building PESQ wheel from source as an isolated binary wheel"
  "$PY310" -I -B -m pip download --disable-pip-version-check --no-deps --no-binary=pesq \
    --dest "$BUILD/src" "pesq==0.0.4"
  PESQ_SDIST="$(find "$BUILD/src" -maxdepth 1 -type f -name 'pesq-0.0.4.tar.gz' | head -1)"
  if [[ -z "$PESQ_SDIST" ]]; then
    echo "pesq source distribution was not downloaded" >&2
    exit 1
  fi
  "$BUILD/b310/bin/python" -I -B -m pip install --disable-pip-version-check --no-index --no-deps \
    --find-links "$WHEELS" "numpy==1.26.4"
  "$BUILD/b310/bin/python" -I -B -m pip wheel --disable-pip-version-check --no-deps \
    --no-build-isolation --wheel-dir "$WHEELS" "$PESQ_SDIST"

  echo "[6/6] checking offline resolution against all three locked environments"
  "$BUILD/b311/bin/python" -I -B -m pip install --disable-pip-version-check --dry-run --ignore-installed \
    --no-index --only-binary=:all: --find-links "$WHEELS" \
    -r "$ROOT/deployment/requirements/cloud-gateway.lock.txt" >/dev/null
  "$BUILD/b311/bin/python" -I -B -m pip install --disable-pip-version-check --dry-run --ignore-installed \
    --no-index --only-binary=:all: --find-links "$WHEELS" \
    -r "$ROOT/deployment/requirements/cloud-apc.lock.txt" "apcaw==1.0.0" >/dev/null
  "$BUILD/b310/bin/python" -I -B -m pip install --disable-pip-version-check --dry-run --ignore-installed \
    --no-index --only-binary=:all: --find-links "$WHEELS" \
    -r "$ROOT/deployment/requirements/cloud-wavmark.lock.txt" "wavmark==0.0.3" >/dev/null

  echo "writing wheelhouse checksums and manifest"
  (cd "$WHEELS" && find . -maxdepth 1 -type f -name '*.whl' -printf '%f\n' | sort | xargs sha256sum > SHA256SUMS)
  "$PY311" -I -B - "$WHEELS" "$ROOT" "$PY311" "$PY310" <<'PY'
import hashlib, json, sys
from pathlib import Path
wheels, root, py311, py310 = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
records = []
for p in sorted(wheels.glob('*.whl')):
    records.append({
        'filename': p.name,
        'size': p.stat().st_size,
        'sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
    })
locks = {
    name: hashlib.sha256((root / 'deployment/requirements' / f'cloud-{name}.lock.txt').read_bytes()).hexdigest()
    for name in ('gateway', 'apc', 'wavmark')
}
manifest = {
    'schema': 'audio-protection-wheelhouse-v1',
    'created': '2026-12-25',
    'python_control': {'gateway': '3.11.9', 'apc': '3.11.9', 'wavmark': '3.10.22'},
    'base_interpreters': {'py311': py311, 'py310': py310},
    'build_tools': {'setuptools': '84.2.1', 'wheel': '0.48.0', 'hatchling': '1.27.0'},
    'lock_sha256': locks,
    'wheel_count': len(records),
    'wheels': records,
}
(wheels / 'wheelhouse_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
(wheels / '.complete').write_text('complete\n', encoding='ascii')
PY

SUCCESS=1
mv "$WHEELS" "$OUTPUT"
trap - EXIT
rm -rf -- "$TMP"
echo "wheelhouse ready: $OUTPUT"
echo "wheels: $(find "$OUTPUT" -maxdepth 1 -type f -name '*.whl' | wc -l), size: $(du -sh "$OUTPUT" | awk '{print $1}')"
