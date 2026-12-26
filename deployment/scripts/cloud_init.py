#!/usr/bin/env python3
"""Initialize cloud runtime by reusing init_local.py; never resets existing secrets."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from cloud_common import (DEPLOY, absolute, base_dir, clean_env, interpreters,
                          lock_file, private_dir, runtime_dir)
from cloud_validate import validate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEPLOY / "config/app.cloud.local.json")
    args = parser.parse_args()
    config = absolute(args.config)
    raw = validate(config)
    runtime = private_dir(runtime_dir(raw))
    with lock_file(runtime / "cloud-init.lock"):
        env = clean_env(runtime)
        base = base_dir(raw)
        # init_local invokes `python -m apcaw keygen`; use ONLY the bundled APC source.
        env["PYTHONPATH"] = str(absolute(raw["apc"]["root"], base) / "upstream/apcaw-python/src")
        # Enforce the conventional private runtime paths before invoking the shared helper.
        expected = [(raw["runtime"]["accounts_file"], runtime / "accounts.json"),
                    (raw["runtime"]["session_secret_file"], runtime / "session_secret"),
                    (raw["apc"]["secret_key_file"], runtime / "keys/apc_demo.sk"),
                    (raw["apc"]["public_key_file"], runtime / "keys/apc_demo.pk")]
        for value, target in expected:
            if absolute(value, base) != target:
                raise ValueError("cloud runtime files must remain inside conventional .runtime paths")
        for subdir in ("keys", "work", "artifacts", "logs", "tmp"):
            private_dir(runtime / subdir)
        for target in [item[1] for item in expected] + [runtime / "local_credentials.txt"]:
            if target.is_symlink():
                raise ValueError(f"refusing symlink runtime file: {target.name}")
            if target.exists() and (not target.is_file() or target.stat().st_uid != os.getuid()):
                raise ValueError(f"unsafe existing runtime file: {target.name}")
        secret = runtime / "session_secret"
        if secret.exists() and len(secret.read_bytes().strip()) < 32:
            raise ValueError("incomplete existing session secret; archive explicitly, never reset automatically")
        result = subprocess.run(
            [str(interpreters(raw)["gateway"]), "-B", str(DEPLOY / "scripts/init_local.py"),
             "--config", str(config)], cwd=DEPLOY, env=env,
            capture_output=True, text=True, timeout=120,
        )
        if result.returncode:
            raise ValueError("shared init_local failed; no subprocess output displayed to avoid secret disclosure")
    print("cloud runtime initialized; existing keys/accounts preserved; no credentials displayed")
    print(f"credentials remain private at {runtime / 'local_credentials.txt'} (do not copy into logs)")
    return 0


if __name__ == "__main__":
    try:
        os.umask(0o077)
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"cloud initialization failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
