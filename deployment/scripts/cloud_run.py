#!/usr/bin/env python3
"""Loopback-only gateway lifecycle; stop uses Linux pidfds, never kill-by-PID."""
from __future__ import annotations

import argparse
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

from cloud_common import (DEPLOY, absolute, atomic_json, clean_env, interpreters,
                          lock_file, private_dir, read_config, require_regular_owned,
                          runtime_dir)
from cloud_validate import validate


def identity(pid: int) -> dict:
    proc = Path(f"/proc/{pid}")
    data = (proc / "stat").read_text()
    # comm may itself contain spaces and ')'; fields after final ')' are stable.
    fields = data[data.rfind(")") + 2:].split()
    return {"pid": pid, "uid": proc.stat().st_uid, "start_ticks": fields[19],
            "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip()}


def managed_handle(record: dict, config: Path) -> int | None:
    pid = record.get("pid")
    if type(pid) is not int or pid <= 1 or record.get("uid") != os.getuid():
        raise ValueError("invalid or foreign managed PID record; no process signaled")
    if record.get("config") != str(config) or not isinstance(record.get("token"), str):
        raise ValueError("PID record does not belong to this config; no process signaled")
    # Open the handle FIRST, then verify /proc identity. A recycled numeric PID
    # can never redirect a later signal, even if it exits after this check.
    try:
        fd = os.pidfd_open(pid, 0)
    except ProcessLookupError:
        return None
    try:
        actual = identity(pid)
        if any(record.get(key) != actual[key] for key in actual):
            raise ValueError("stale/reused PID identity; refusing to signal")
        env = (Path(f"/proc/{pid}") / "environ").read_bytes().split(b"\0")
        if (f"CLOUD_MANAGED_TOKEN={record['token']}".encode() not in env or
                f"DEPLOYMENT_CONFIG={config}".encode() not in env):
            raise ValueError("PID management token/config mismatch; refusing to signal")
        return fd
    except BaseException:
        os.close(fd)
        raise


def running(fd: int) -> bool:
    import select
    return not select.select([fd], [], [], 0)[0]


def command(raw: dict) -> list[str]:
    return [str(interpreters(raw)["gateway"]), "-B", "-m", "uvicorn", "api.app:app",
            "--app-dir", str(DEPLOY), "--host", "127.0.0.1",
            "--port", str(raw["server"].get("port", 8000)), "--workers", "1",
            "--limit-concurrency", "16", "--timeout-keep-alive", "5", "--log-level", "info",
            "--no-access-log", "--no-proxy-headers"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "stop", "status", "serve"))
    parser.add_argument("--config", type=Path, default=DEPLOY / "config/app.cloud.local.json")
    args = parser.parse_args()
    if args.action != "serve" and (
        not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal")
    ):
        raise ValueError("Linux pidfd support required; unsafe kill-by-PID fallback is disabled")
    config = absolute(args.config)
    raw = read_config(config)
    runtime = private_dir(runtime_dir(raw))
    pidfile = runtime / "cloud-gateway.pid.json"
    if args.action == "serve":
        validate(config, initialized=True)
        env = clean_env(runtime)
        env["DEPLOYMENT_CONFIG"] = str(config)
        os.chdir(DEPLOY)
        os.execve(command(raw)[0], command(raw), env)
    with lock_file(runtime / "cloud-gateway.lock"):
        if pidfile.exists() or pidfile.is_symlink():
            require_regular_owned(pidfile)
            record = json.loads(pidfile.read_text())
            fd = managed_handle(record, config)
            alive = fd is not None and running(fd)
            if args.action == "status":
                if fd is not None:
                    os.close(fd)
                print("running (managed loopback gateway)" if alive else "stopped (stale record)")
                return 0 if alive else 3
            if args.action == "start" and alive:
                os.close(fd)
                print("managed gateway already running; unchanged")
                return 0
            if args.action == "stop" and alive:
                try:
                    signal.pidfd_send_signal(fd, signal.SIGTERM)
                    deadline = time.monotonic() + 15
                    while running(fd) and time.monotonic() < deadline:
                        time.sleep(0.1)
                    if running(fd):
                        # Handle is still bound to the exact original process.
                        signal.pidfd_send_signal(fd, signal.SIGKILL)
                        deadline = time.monotonic() + 5
                        while running(fd) and time.monotonic() < deadline:
                            time.sleep(0.1)
                        if running(fd):
                            raise ValueError("managed gateway has not exited; PID record preserved")
                finally:
                    os.close(fd)
                fd = None
                print("stopped only the recorded, identity-verified gateway")
            if fd is not None:
                os.close(fd)
            pidfile.unlink()
        if args.action in ("stop", "status"):
            print("no managed gateway running")
            return 3 if args.action == "status" else 0
        validate(config, initialized=True)
        # Fail on an occupied port rather than adopting an unrelated listener.
        with socket.socket() as sock:
            # Ignore TIME_WAIT from a just-stopped server, but still fail on an active listener.
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", raw["server"].get("port", 8000)))
        env = clean_env(runtime)
        token = secrets.token_hex(24)
        env.update(DEPLOYMENT_CONFIG=str(config), CLOUD_MANAGED_TOKEN=token)
        logs = private_dir(runtime / "logs")
        logpath = logs / "cloud-gateway.log"
        logfd = os.open(logpath, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            os.fchmod(logfd, 0o600)
            proc = subprocess.Popen(command(raw), cwd=DEPLOY, env=env,
                                    stdin=subprocess.DEVNULL, stdout=logfd, stderr=logfd,
                                    start_new_session=True)
        finally:
            os.close(logfd)
        record = identity(proc.pid)
        record.update(config=str(config), token=token)
        try:
            atomic_json(pidfile, record, overwrite=False)
        except BaseException:
            # Popen's unreaped direct child cannot have its numeric PID reused.
            proc.terminate()
            proc.wait(timeout=10)
            raise
        time.sleep(1)
        if proc.poll() is not None:
            pidfile.unlink(missing_ok=True)
            raise ValueError("gateway exited during startup; inspect private runtime log locally")
        print("started managed loopback gateway; HTTP readiness must be verified separately")
        print(f"private log: {logpath}")
    return 0


if __name__ == "__main__":
    try:
        os.umask(0o077)
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"cloud lifecycle failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
