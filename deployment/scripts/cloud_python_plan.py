#!/usr/bin/env python3
"""Print (NEVER execute) an exact-version, SHA256-gated user-prefix CPython build plan."""
from __future__ import annotations

import argparse
import re
import shlex
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, choices=("3.11.9", "3.10.22"))
    parser.add_argument("--archive", required=True, type=Path, help="previously obtained Python-X.Y.Z.tar.xz")
    parser.add_argument("--sha256", required=True,
                        help="64 hex from independently authenticated official release metadata")
    parser.add_argument("--prefix", required=True, type=Path, help="new user-owned absolute installation prefix")
    parser.add_argument("--build-dir", required=True, type=Path, help="new disposable user-owned build directory")
    parser.add_argument("--jobs", type=int, choices=(1, 2, 4), default=2)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.sha256) or len(set(args.sha256.lower())) < 4:
        parser.error("--sha256 must be a real independently verified 64-hex digest, not a placeholder")
    if args.archive.name != f"Python-{args.version}.tar.xz":
        parser.error("archive basename must match exact selected release")
    if not all(p.is_absolute() for p in (args.archive, args.prefix, args.build_dir)):
        parser.error("archive, prefix and build-dir must be absolute paths")
    if args.prefix == args.build_dir or args.prefix in args.build_dir.parents or args.build_dir in args.prefix.parents:
        parser.error("prefix and build-dir must be independent directories")
    q = shlex.quote
    version = args.version
    binary = "python" + ".".join(version.split(".")[:2])
    print(f'''# PRINTED PLAN ONLY. Review and run separately on a fresh authorized Ubuntu 22.04 host.
# Get official Python {version} release metadata and authenticate it independently first.
# Never trust a checksum downloaded beside an unauthenticated archive as the sole anchor.
# Prerequisites (administrator-prepared; this plan does not install system packages):
# C/C++ toolchain, make, pkg-config, xz-utils, libssl-dev, zlib1g-dev, libbz2-dev,
# libreadline-dev, libsqlite3-dev, libffi-dev, liblzma-dev, libncurses-dev, uuid-dev.
set -euo pipefail
umask 077
unset PYTHONPATH PYTHONHOME PYTHONUSERBASE LD_PRELOAD LD_LIBRARY_PATH CONFIG_SITE
ARCHIVE={q(str(args.archive))}
PREFIX={q(str(args.prefix))}
BUILD={q(str(args.build_dir))}
EXPECTED={q(args.sha256.lower())}
test "$(id -u)" -ne 0  # user-space only, never root
if [ -e "$PREFIX" ] || [ -L "$PREFIX" ] || [ -e "$BUILD" ] || [ -L "$BUILD" ]; then
  printf '%s\\n' 'refuse existing prefix or build-dir; do not overwrite a Python installation' >&2
  exit 1
fi
test -f "$ARCHIVE" && test ! -L "$ARCHIVE"
printf '%s  %s\\n' "$EXPECTED" "$ARCHIVE" | sha256sum --check --strict -
# Checksum verified BEFORE extraction/configure/build.
mkdir -m 700 "$BUILD"
tar --extract --xz --file "$ARCHIVE" --directory "$BUILD" --no-same-owner --no-same-permissions
cd "$BUILD/Python-{version}"
./configure --prefix="$PREFIX" --with-ensurepip=install
make -j{args.jobs}
make test TESTOPTS='-j{args.jobs} test_ssl test_hashlib test_venv test_ensurepip'
make altinstall  # user prefix only; never replaces /usr/bin/python3
"$PREFIX/bin/{binary}" -I -c 'import sys,ssl,sqlite3,bz2,lzma,ctypes,venv,ensurepip,os,signal; assert sys.version_info[:3] == {tuple(map(int, version.split('.')))!r}; assert hasattr(os,"pidfd_open") and hasattr(signal,"pidfd_send_signal"), "Linux pidfd interfaces required: rebuild with supported kernel headers"; print(sys.version.split()[0], ssl.OPENSSL_VERSION)'
# Record the verified archive digest and compiler/configure output in the deployment manifest.
# Do not delete the archive/build until target-wheel installation and CPU smoke validation succeed.
''')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
