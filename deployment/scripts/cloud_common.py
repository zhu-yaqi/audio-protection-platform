#!/usr/bin/env python3
"""Shared stdlib-only helpers for the opt-in, user-owned cloud deployment."""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path

DEPLOY = Path(__file__).resolve().parents[1]
VERSIONS = {"gateway": "3.11.9", "apc": "3.11.9", "wavmark": "3.10.22"}
MODEL_HASHES = {
    "official": "7a3d873d115c2c644685fb4cf109bdb299718296b88c871d3cf1c8e4cbc13144",
    "wavmark_cv": "6619237d34f086bb6f36599b2c58559d9d79bc99e9752423f3c4e7b5513e0249",
}


def absolute(path: str | Path, base: Path = DEPLOY) -> Path:
    # Do NOT resolve the executable symlink: doing so loses the venv identity.
    return Path(os.path.abspath(Path(base) / Path(path).expanduser()))


def read_config(path: Path) -> dict:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if raw.get("server", {}).get("host") != "127.0.0.1":
        raise ValueError("cloud gateway must bind exactly 127.0.0.1")
    port = raw.get("server", {}).get("port", 8000)
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("cloud port must be an integer in 1024..65535")
    for name in ("apc", "wavmark"):
        if raw.get("limits", {}).get(name + "_concurrency") != 1:
            raise ValueError(f"{name} concurrency must be 1")
        if raw.get(name, {}).get("threads") not in (1, 2, 4):
            raise ValueError(f"invalid {name} thread budget")
    return raw


def base_dir(raw: dict) -> Path:
    return absolute(raw.get("paths_base", str(DEPLOY)))


def runtime_dir(raw: dict) -> Path:
    return absolute(raw["runtime"]["runtime_dir"], base_dir(raw))


def interpreters(raw: dict) -> dict[str, Path]:
    base = base_dir(raw)
    return {name: absolute(raw[name]["python"], base) for name in VERSIONS}


def private_dir(path: Path) -> Path:
    # Refuse a symlink at every existing component, not just the leaf.
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ValueError(f"runtime directory must not traverse symlinks: {component}")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.stat().st_uid != os.getuid():
        raise ValueError(f"runtime must be owned by current user: {path}")
    path.chmod(0o700)
    return path


def atomic_json(path: Path, data: dict, overwrite: bool = True) -> None:
    if path.is_symlink():
        raise ValueError(f"refusing symlink: {path}")
    fd, temp = tempfile.mkstemp(prefix="." + path.name, dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if overwrite:
            os.replace(temp, path)
        else:
            os.link(temp, path)  # atomic no-clobber publication
    finally:
        Path(temp).unlink(missing_ok=True)


@contextlib.contextmanager
def lock_file(path: Path):
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        if os.fstat(fd).st_uid != os.getuid():
            raise ValueError("lock belongs to another user")
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def clean_env(runtime: Path | None = None, threads: int = 2) -> dict[str, str]:
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("PYTHON", "PIP_", "UVICORN_")) or key in {
            "VIRTUAL_ENV", "CONDA_PREFIX", "CONDA_DEFAULT_ENV", "DEPLOYMENT_WORKER_DEBUG",
            "LD_PRELOAD", "LD_LIBRARY_PATH", "DEPLOYMENT_CONFIG", "WEB_CONCURRENCY",
        }:
            env.pop(key, None)
    env.update(CUDA_VISIBLE_DEVICES="", PYTHONDONTWRITEBYTECODE="1",
               PYTHONNOUSERSITE="1", PYTHONUNBUFFERED="1", HF_HUB_OFFLINE="1",
               TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
               OMP_NUM_THREADS=str(threads), MKL_NUM_THREADS=str(threads),
               OPENBLAS_NUM_THREADS=str(threads), NUMEXPR_NUM_THREADS=str(threads))
    if runtime is not None:
        for variable, relative in {
            "XDG_CACHE_HOME": "cache", "NUMBA_CACHE_DIR": "cache/numba",
            "TORCH_HOME": "cache/torch", "HF_HOME": "cache/huggingface",
            "MPLCONFIGDIR": "cache/matplotlib", "TMPDIR": "tmp",
        }.items():
            env[variable] = str(private_dir(runtime / relative))
    return env


def probe_python(python: Path) -> dict:
    result = subprocess.run(
        [str(python), "-I", "-B", "-c",
         "import sys,json;print(json.dumps(dict(version='.'.join(map(str,sys.version_info[:3])),"
         "prefix=sys.prefix,base_prefix=sys.base_prefix)))"],
        check=True, capture_output=True, text=True, timeout=20, env=clean_env(),
    )
    return json.loads(result.stdout)


def check_version(role: str, python: Path) -> dict:
    info = probe_python(python)
    if info["version"] != VERSIONS[role]:
        raise ValueError(f"{role}: expected Python {VERSIONS[role]}, found {info['version']}; refusing changes")
    return info


def pins(role: str) -> dict[str, str]:
    result = {}
    for line in (DEPLOY / "requirements" / f"cloud-{role}.lock.txt").read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            name, version = line.split("==")
            result[re.sub(r"[-_.]+", "-", name.lower())] = version
    if role == "apc":
        result["apcaw"] = "1.0.0"
    if role == "wavmark":
        result["wavmark"] = "0.0.3"
    return result


def require_regular_owned(path: Path) -> None:
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid():
        raise ValueError(f"expected current-user regular file: {path}")
