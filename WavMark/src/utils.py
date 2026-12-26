"""Shared utilities for the WavMark Stage 03 reproduction pipeline."""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "stage03_pilot.yaml"


def ensure_dir(path):
    Path(path).mkdir(parents=True, exist_ok=True)
    return Path(path)


def sha256_file(path, chunk_size=1 << 20):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def stable_seed(*parts):
    """Deterministic 64-bit seed from arbitrary string/int parts."""
    text = "|".join(str(p) for p in parts)
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "little", signed=False) % (2 ** 63 - 1)


def load_yaml(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_yaml(path, data):
    ensure_dir(Path(path).parent)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)


def atomic_json_dump(path, data):
    ensure_dir(Path(path).parent)
    tmp = str(path) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def json_safe(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    return value


def set_torch_threads(n):
    try:
        import torch
        torch.set_num_threads(int(n))
    except Exception:  # noqa: BLE001
        pass
    os.environ.setdefault("OMP_NUM_THREADS", str(n))
    os.environ.setdefault("MKL_NUM_THREADS", str(n))


def config_hash(path):
    return sha256_file(path)


def prepare_process_env(project_root=PROJECT_ROOT):
    """Set project-local cache/temp directories for the current process."""
    root = Path(project_root)
    mapping = {
        "CONDA_PKGS_DIRS": root / ".cache" / "conda_pkgs",
        "PIP_CACHE_DIR": root / ".cache" / "pip",
        "HF_HOME": root / ".cache" / "huggingface",
        "TORCH_HOME": root / ".cache" / "torch",
        "MPLCONFIGDIR": root / ".cache" / "matplotlib",
        "XDG_CACHE_HOME": root / ".cache",
        "TMPDIR": root / ".cache" / "tmp",
    }
    for key, value in mapping.items():
        ensure_dir(value)
        os.environ[key] = str(value)
