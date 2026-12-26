#!/usr/bin/env python3
"""Generate a private cloud config from a reviewed tunnel/website template."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cloud_common import DEPLOY, absolute, atomic_json, check_version, read_config


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=("tunnel", "website"))
    parser.add_argument("--cores", type=int, choices=(2, 4), default=4)
    parser.add_argument("--port", type=int, default=8000, help="loopback port (1024-65535)")
    parser.add_argument("--template", type=Path, help="explicit template, useful for isolated staging")
    parser.add_argument("--output", type=Path, default=DEPLOY / "config/app.cloud.local.json")
    parser.add_argument("--paths-base", type=Path, default=DEPLOY)
    for role in ("gateway", "apc", "wavmark"):
        parser.add_argument(f"--{role}-python", help="explicit executable; exact version checked")
    args = parser.parse_args()
    template = args.template or DEPLOY / f"config/app.{args.mode}.example.json"
    raw = json.loads(template.read_text(encoding="utf-8"))
    if not 1024 <= args.port <= 65535:
        raise ValueError("port must be in 1024..65535")
    raw.setdefault("server", {})["port"] = args.port
    base = args.paths_base.expanduser().resolve()
    raw["paths_base"] = str(base)
    raw["deployment_mode"] = args.mode
    raw["cloud"] = {"mode": args.mode, "cores": args.cores}
    for role, default in {
        "gateway": ".venv/bin/python", "apc": "../APC/.venv/bin/python",
        "wavmark": "../WavMark/.venv/bin/python",
    }.items():
        explicit = getattr(args, role + "_python")
        python = absolute(explicit or default, base)
        if explicit:
            check_version(role, python)
        raw.setdefault(role, {})["python"] = str(python)
    raw["apc"]["root"] = "../APC"
    raw["wavmark"]["root"] = "../WavMark"
    raw["apc"]["threads"] = 1 if args.cores == 2 else 2
    raw["wavmark"]["threads"] = args.cores
    raw.setdefault("limits", {}).update(apc_concurrency=1, wavmark_concurrency=1)
    raw.setdefault("runtime", {}).update(
        runtime_dir=".runtime", accounts_file=".runtime/accounts.json",
        session_secret_file=".runtime/session_secret")
    raw["apc"].update(secret_key_file=".runtime/keys/apc_demo.sk",
                      public_key_file=".runtime/keys/apc_demo.pk")
    raw.setdefault("server", {}).update(host="127.0.0.1", enable_docs=False)
    if args.mode == "website":
        raw.setdefault("session", {})["cookie_secure"] = True
    output = absolute(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Existing config is never implicitly overwritten (including mode changes).
    if output.exists() or output.is_symlink():
        if output.is_symlink() or json.loads(output.read_text()) != raw:
            raise ValueError("existing cloud config differs; archive it explicitly before regenerating")
        read_config(output)
        print(f"unchanged cloud config: {output}")
    else:
        atomic_json(output, raw, overwrite=False)
        read_config(output)
        print(f"created cloud config: {output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f"cloud configure failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
