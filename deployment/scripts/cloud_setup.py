#!/usr/bin/env python3
"""Create three NEW venvs using explicit exact-version base interpreters (offline)."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from cloud_common import (DEPLOY, VERSIONS, absolute, atomic_json, check_version,
                          clean_env, lock_file, pins)

MARKER = ".cloud-venv.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for role in VERSIONS:
        parser.add_argument(f"--{role}-python", required=True, type=Path,
                            help="absolute base interpreter; never inferred from PATH")
    parser.add_argument("--root", type=Path, default=DEPLOY.parent,
                        help="workspace containing sibling APC, WavMark, deployment")
    parser.add_argument("--wheelhouse", type=Path,
                        help="offline, trusted wheel directory (including apcaw/wavmark wheels)")
    parser.add_argument("--create-only", action="store_true", help="create empty envs; do not install anything")
    parser.add_argument("--dry-run", action="store_true", help="preflight only, no writes")
    args = parser.parse_args()
    root = args.root.expanduser().resolve()
    if args.create_only and args.wheelhouse:
        parser.error("--create-only and --wheelhouse are mutually exclusive")
    if not args.create_only and not args.wheelhouse:
        parser.error("provide --wheelhouse for offline installation, or explicitly --create-only")
    wheelhouse = args.wheelhouse.expanduser().resolve() if args.wheelhouse else None
    if wheelhouse and not wheelhouse.is_dir():
        raise ValueError("wheelhouse directory does not exist")
    targets = {"gateway": root / "deployment/.venv", "apc": root / "APC/.venv",
               "wavmark": root / "WavMark/.venv"}
    bases = {}
    # Complete all preflights before creating even the first venv.
    for role, target in targets.items():
        python = getattr(args, role + "_python").expanduser()
        if not python.is_absolute():
            raise ValueError(f"{role}: base interpreter must be absolute")
        bases[role] = python
        check_version(role, python)
        if not target.parent.is_dir():
            raise ValueError(f"missing sibling project directory: {target.parent}")
        for component in (target, *target.parents):
            if component.is_symlink():
                raise ValueError(f"venv target must not traverse symlinks: {component}")
        if target.exists():
            check_version(role, target / "bin/python")
            marker = target / MARKER
            if not marker.is_file() or marker.is_symlink():
                raise ValueError(f"refusing pre-existing unmanaged venv: {target}")
            expected = {"role": role, "version": VERSIONS[role],
                        "status": "empty" if args.create_only else "ready"}
            if json.loads(marker.read_text()) != expected:
                raise ValueError(f"incomplete/incompatible venv: {target}; archive it manually, never overwritten")
            info = check_version(role, target / "bin/python")
            if absolute(info["prefix"]) != target or info["prefix"] == info["base_prefix"]:
                raise ValueError(f"not an independent venv: {target}")
            print(f"preserve ready managed venv without installing: {target}")
        else:
            print(f"new {role} venv: {target} (Python {VERSIONS[role]})")
    if args.dry_run:
        print("preflight complete; no files or environments changed")
        return 0
    # A single root-local lock serializes concurrent cloud_setup invocations.
    with lock_file(root / "deployment/.cloud-setup.lock"):
        for role, target in targets.items():
            if target.exists():
                # A concurrent invocation must not make us adopt an unexpected directory.
                marker = target / MARKER
                if not marker.is_file() or marker.is_symlink() or json.loads(marker.read_text()) != {
                    "role": role, "version": VERSIONS[role],
                    "status": "empty" if args.create_only else "ready"
                }:
                    raise ValueError(f"target changed during setup: {target}")
                continue
            target.mkdir(mode=0o700)
            atomic_json(target / MARKER, {"role": role, "version": VERSIONS[role], "status": "creating"})
            env = clean_env()
            subprocess.run([str(bases[role]), "-I", "-B", "-m", "venv", str(target)],
                           check=True, env=env)
            python = target / "bin/python"
            info = check_version(role, python)
            if absolute(info["prefix"]) != target or info["prefix"] == info["base_prefix"]:
                raise ValueError(f"venv isolation check failed: {target}")
            if not args.create_only:
                command = [str(python), "-I", "-B", "-m", "pip", "--isolated", "install",
                           "--disable-pip-version-check", "--no-index", "--no-cache-dir",
                           "--only-binary=:all:", "--no-deps", "--find-links", str(wheelhouse),
                           "-r", str(DEPLOY / "requirements" / f"cloud-{role}.lock.txt")]
                if role == "apc":
                    command.append("apcaw==1.0.0")
                if role == "wavmark":
                    command.append("wavmark==0.0.3")
                subprocess.run(command, check=True, env=env)
                subprocess.run([str(python), "-I", "-B", "-m", "pip", "check"], check=True, env=env)
            atomic_json(target / MARKER, {"role": role, "version": VERSIONS[role],
                                         "status": "empty" if args.create_only else "ready"})
    print("complete; existing environments were never installed into or overwritten")
    if args.create_only:
        print("empty venvs are intentionally not marked ready; archive/remove ONLY these new empty dirs before full setup")
    return 0


if __name__ == "__main__":
    try:
        os.umask(0o077)
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"cloud setup failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
