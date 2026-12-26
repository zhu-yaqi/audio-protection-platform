#!/usr/bin/env python3
"""Validate exact interpreters, locked packages, source origins and model hashes."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from cloud_common import (DEPLOY, MODEL_HASHES, absolute, base_dir, check_version,
                          clean_env, interpreters, pins, read_config, runtime_dir)


def validate(config: Path, *, models: bool = True, initialized: bool = False) -> dict:
    raw = read_config(config)
    base = base_dir(raw)
    executables = interpreters(raw)
    if len(set(executables.values())) != 3:
        raise ValueError("three separate interpreter paths are required")
    prefixes = set()
    for role, python in executables.items():
        info = check_version(role, python)
        if info["prefix"] in prefixes:
            raise ValueError("the three environments must have distinct sys.prefix values")
        prefixes.add(info["prefix"])
        expected = pins(role)
        source = None
        module = None
        if role != "gateway":
            source = absolute(raw[role]["root"], base) / "upstream" / (
                "apcaw-python/src" if role == "apc" else "wavmark/src")
            module = "apcaw" if role == "apc" else "wavmark"
            if not (source / module / "__init__.py").is_file():
                raise ValueError(f"missing bundled {role} source tree")
        code = r'''
import importlib, importlib.metadata as m, importlib.util, json, pathlib, sys
expected=json.loads(sys.argv[1]); source=sys.argv[2]; module=sys.argv[3]
if source: sys.path.insert(0, source)
for name,version in expected.items():
    try: actual=m.version(name)
    except m.PackageNotFoundError: raise SystemExit('missing locked package: '+name)
    if actual != version: raise SystemExit('version mismatch: '+name+' expected '+version+' found '+actual)
if module:
    origin=pathlib.Path(importlib.util.find_spec(module).origin).resolve()
    if not origin.is_relative_to(pathlib.Path(source).resolve()):
        raise SystemExit('source origin is not inside bundled project: '+module)
if module=='wavmark':
    import torch, torchaudio
    if torch.version.cuda is not None: raise SystemExit('CPU-only PyTorch required')
    import wavmark
    sys.path.insert(0,str(pathlib.Path(source).parents[2]))
    import src.audio, src.stage06c.eval_model
elif module=='apcaw':
    import apcaw, apcaw.io, soundfile, scipy
else:
    import fastapi, uvicorn, multipart
print('validated')
'''
        result = subprocess.run(
            [str(python), "-I", "-B", "-c", code, json.dumps(expected),
             str(source) if source else "", module or ""],
            capture_output=True, text=True, timeout=120, env=clean_env(),
        )
        if result.returncode:
            # Emit package mismatch diagnostics only; never import traceback/environment content.
            detail = (result.stderr or "").strip().splitlines()
            safe = detail[-1] if detail and detail[-1].startswith(("missing locked package:", "version mismatch:", "CPU-only", "source origin")) else "package/import verification failed"
            raise ValueError(f"{role}: {safe}")
        print(f"validated {role}: Python {info['version']}, locked dependencies, bundled source origin")
    if models:
        specs = raw["wavmark"].get("models", {})
        if set(specs) != set(MODEL_HASHES):
            raise ValueError("exactly official and wavmark_cv models are required")
        for name, expected_hash in MODEL_HASHES.items():
            spec = specs[name]
            if spec.get("sha256") != expected_hash:
                raise ValueError(f"unexpected configured SHA256: {name}")
            path = absolute(spec["checkpoint"], base)
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != expected_hash:
                raise ValueError(f"checkpoint SHA256 mismatch: {name}")
            print(f"validated model SHA256: {name}")
        if specs["wavmark_cv"].get("step") != 69350:
            raise ValueError("WavMark-CV must require step 69350")
    if initialized:
        runtime = runtime_dir(raw)
        for file in (runtime / "accounts.json", runtime / "session_secret",
                     runtime / "keys/apc_demo.sk", runtime / "keys/apc_demo.pk"):
            if not file.is_file() or file.is_symlink():
                raise ValueError(f"runtime is not initialized: missing safe {file.name}")
            if file.stat().st_uid != __import__("os").getuid():
                raise ValueError("runtime files must belong to current user")
        for file in (runtime / "accounts.json", runtime / "session_secret", runtime / "keys/apc_demo.sk"):
            if file.stat().st_mode & 0o077:
                raise ValueError(f"private runtime file permissions too broad: {file.name}")
        if len((runtime / "session_secret").read_bytes().strip()) < 32:
            raise ValueError("session secret is incomplete")
        print("validated initialized runtime file presence and private permissions (contents not displayed)")
    return raw


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEPLOY / "config/app.cloud.local.json")
    parser.add_argument("--skip-models", action="store_true", help="package preflight only; not full readiness")
    parser.add_argument("--initialized", action="store_true")
    args = parser.parse_args()
    validate(absolute(args.config), models=not args.skip_models, initialized=args.initialized)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"cloud validation failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
