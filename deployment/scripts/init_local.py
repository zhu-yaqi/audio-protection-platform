#!/usr/bin/env python3
"""Initialize local runtime files for the unified deployment (no secrets printed).

Creates:
  config/app.local.json (copied from app.example.json when missing)
  .runtime/keys/apc_demo.sk + apc_demo.pk (via the official apcaw keygen CLI)
  .runtime/session_secret
  .runtime/accounts.json + .runtime/local_credentials.txt (mode 0600)

Existing keys/accounts are preserved unless explicit reset flags are passed.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

DEPLOYMENT_ROOT = Path(__file__).resolve().parents[1]
if str(DEPLOYMENT_ROOT) not in sys.path:
    sys.path.insert(0, str(DEPLOYMENT_ROOT))

from api.auth import hash_password  # noqa: E402
from api.settings import Settings  # noqa: E402


def _ensure_runtime_dirs(settings: Settings) -> None:
    for d in (settings.runtime_dir, settings.work_root, settings.artifacts_root,
              settings.runtime_dir / "keys", settings.runtime_dir / "logs",
              settings.runtime_dir / "tmp"):
        d.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(d, 0o700)
        except OSError:
            pass


def _ensure_config(config_path: Path) -> Path:
    example = DEPLOYMENT_ROOT / "config" / "app.example.json"
    if not config_path.is_file():
        if not example.is_file():
            raise SystemExit(f"missing example config: {example}")
        config_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(example, config_path)
        print(f"created config: {config_path}")
    return config_path


def _ensure_apc_keys(settings: Settings, force_reset: bool) -> None:
    sk = Path(settings.apc_secret_key_file)
    pk = Path(settings.apc_public_key_file)
    sk.parent.mkdir(parents=True, exist_ok=True)
    if force_reset:
        for p in (sk, pk):
            if p.exists():
                p.unlink()
        print("WARNING: resetting APC demo keypair (old watermarked demo files will not verify).")
    if sk.exists() or pk.exists():
        if not (sk.is_file() and pk.is_file()):
            raise SystemExit(
                "incomplete APC keypair exists; refusing to overwrite automatically. "
                "Pass --force-reset-keys only if you intentionally want a new demo keypair."
            )
        try:
            os.chmod(sk, 0o600)
            os.chmod(pk, 0o644)
        except OSError:
            pass
        print(f"APC demo keypair already present: {pk.name} (private key not displayed)")
        return
    if not settings.apc_python.is_file():
        raise SystemExit(f"APC Python environment not found: {settings.apc_python}")
    env = os.environ.copy()
    env.update({
        "CUDA_VISIBLE_DEVICES": "",
        "PYTHONDONTWRITEBYTECODE": "1",
        "OMP_NUM_THREADS": "2",
        "MKL_NUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
        "NUMEXPR_NUM_THREADS": "2",
    })
    proc = subprocess.run(
        [str(settings.apc_python), "-B", "-m", "apcaw", "keygen",
         "--secret-out", str(sk), "--public-out", str(pk)],
        cwd=str(DEPLOYMENT_ROOT), env=env, capture_output=True, text=True, timeout=60,
    )
    if proc.returncode != 0:
        raise SystemExit(
            f"apcaw keygen failed (exit {proc.returncode}); is apcaw installed in {settings.apc_python}?"
        )
    os.chmod(sk, 0o600)
    os.chmod(pk, 0o644)
    # Do not print stdout: it includes the new public key; key material stays out of logs.
    print("APC demo keypair generated with apcaw keygen (private key not displayed, mode 0600)")


def _ensure_session_secret(settings: Settings) -> None:
    path = Path(settings.session_secret_file)
    if path.is_file() and len(path.read_bytes().strip()) >= 32:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        print("session signing secret already present (unchanged)")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(secrets.token_hex(32).encode("ascii"))
    os.chmod(path, 0o600)
    print("generated session signing secret (mode 0600)")


def _ensure_accounts(settings: Settings, reset: bool) -> None:
    accounts_path = Path(settings.accounts_file)
    creds_path = settings.runtime_dir / "local_credentials.txt"
    if accounts_path.is_file() and not reset:
        try:
            os.chmod(accounts_path, 0o600)
        except OSError:
            pass
        print(f"accounts already present: {accounts_path} (use --reset-accounts to regenerate)")
        return
    admin_pw = os.environ.get("ADMIN_PASSWORD") or secrets.token_urlsafe(12)
    teacher_pw = os.environ.get("TEACHER_PASSWORD") or secrets.token_urlsafe(12)
    if len(admin_pw) < 8 or len(teacher_pw) < 8:
        raise SystemExit("ADMIN_PASSWORD/TEACHER_PASSWORD must contain at least 8 characters")
    accounts = {
        "schema": "deployment-local-accounts-v1",
        "accounts": [
            {"username": "admin", "role": "admin", "password_hash": hash_password(admin_pw)},
            {"username": "teacher", "role": "teacher", "password_hash": hash_password(teacher_pw)},
        ],
    }
    accounts_path.parent.mkdir(parents=True, exist_ok=True)
    accounts_path.write_text(json.dumps(accounts, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(accounts_path, 0o600)
    creds_path.write_text(
        "Local course-demo credentials (keep private; do not commit or share publicly)\n"
        f"admin / {admin_pw}    (role: admin)\n"
        f"teacher / {teacher_pw}    (role: teacher)\n"
        "Keep this file private; do not commit or share it publicly.\n",
        encoding="utf-8",
    )
    os.chmod(creds_path, 0o600)
    print(f"accounts initialized for admin and teacher (hashes in {accounts_path})")
    print(f"plaintext local credentials written once to: {creds_path} (mode 0600)")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(DEPLOYMENT_ROOT / "config" / "app.local.json"))
    parser.add_argument("--reset-accounts", action="store_true",
                        help="generate new random admin/teacher passwords and overwrite local_credentials.txt")
    parser.add_argument("--force-reset-keys", action="store_true",
                        help="DANGER: regenerate the APC demo keypair (old sample signatures will stop verifying)")
    args = parser.parse_args(argv)
    config_path = _ensure_config(Path(args.config).expanduser().resolve())
    settings = Settings.from_file(config_path)
    _ensure_runtime_dirs(settings)
    _ensure_apc_keys(settings, args.force_reset_keys)
    _ensure_session_secret(settings)
    _ensure_accounts(settings, args.reset_accounts)
    print(f"runtime directory: {settings.runtime_dir}")
    print("next: bash scripts/start.sh")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
