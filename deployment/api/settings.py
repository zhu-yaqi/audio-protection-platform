"""Configuration loading and validation for the unified deployment gateway."""
from __future__ import annotations

import copy
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

APP_ROOT = Path(__file__).resolve().parents[1]


class ConfigError(RuntimeError):
    pass


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _resolve(base: Path, value: str | os.PathLike) -> Path:
    p = Path(value).expanduser()
    return Path(os.path.abspath(p if p.is_absolute() else base / p))


@dataclass(frozen=True)
class Limits:
    max_upload_bytes: int = 20 * 1024 * 1024
    apc_max_upload_bytes: int = 12 * 1024 * 1024
    wavmark_max_upload_bytes: int = 20 * 1024 * 1024
    apc_timeout_seconds: float = 30.0
    wavmark_timeout_seconds: float = 180.0
    apc_queue_timeout_seconds: float = 10.0
    wavmark_queue_timeout_seconds: float = 20.0
    apc_concurrency: int = 2
    wavmark_concurrency: int = 1
    apc_max_duration_seconds: float = 30.0
    wavmark_max_duration_seconds: float = 30.0
    artifact_ttl_seconds: float = 3600.0
    workdir_ttl_seconds: float = 3600.0
    cleanup_interval_seconds: float = 300.0
    login_rate_limit: int = 8
    login_rate_window_seconds: float = 60.0
    api_rate_limit: int = 120
    api_rate_window_seconds: float = 60.0
    allowed_audio_extensions: tuple[str, ...] = (
        ".wav", ".flac", ".mp3", ".ogg", ".opus", ".aif", ".aiff", ".m4a", ".aac",
    )

    def public_dict(self) -> dict:
        return {
            "max_upload_bytes": self.wavmark_max_upload_bytes,
            "apc_max_upload_bytes": self.apc_max_upload_bytes,
            "wavmark_max_upload_bytes": self.wavmark_max_upload_bytes,
            "apc_max_duration_seconds": self.apc_max_duration_seconds,
            "wavmark_max_duration_seconds": self.wavmark_max_duration_seconds,
            "apc_concurrency": self.apc_concurrency,
            "wavmark_concurrency": self.wavmark_concurrency,
            "apc_timeout_seconds": self.apc_timeout_seconds,
            "wavmark_timeout_seconds": self.wavmark_timeout_seconds,
            "artifact_ttl_seconds": self.artifact_ttl_seconds,
            "allowed_audio_extensions": list(self.allowed_audio_extensions),
        }


@dataclass(frozen=True)
class Settings:
    config_path: Path
    app_root: Path
    paths_base: Path
    apc_root: Path
    wavmark_root: Path
    apc_python: Path
    wavmark_python: Path
    runtime_dir: Path
    accounts_file: Path
    session_secret_file: Path
    apc_secret_key_file: Path
    apc_public_key_file: Path
    cases_data_file: Path
    wavmark_models: dict
    limits: Limits
    cookie_name: str = "wcp_session"
    session_ttl_seconds: int = 8 * 3600
    cookie_secure: bool = False
    enable_docs: bool = True
    apc_threads: int = 2
    wavmark_threads: int = 4
    wavmark_detection_threshold: float = 0.8
    raw: dict = field(default_factory=dict)

    @property
    def frontend_dir(self) -> Path:
        return self.app_root / "frontend"

    @property
    def services_dir(self) -> Path:
        return self.app_root / "services"

    @property
    def work_root(self) -> Path:
        return self.runtime_dir / "work"

    @property
    def artifacts_root(self) -> Path:
        return self.runtime_dir / "artifacts"

    @classmethod
    def from_file(cls, path: str | os.PathLike | None = None,
                  overrides: dict | None = None) -> "Settings":
        if path is None:
            env_path = os.environ.get("DEPLOYMENT_CONFIG")
            if env_path:
                path = env_path
            else:
                local = APP_ROOT / "config" / "app.local.json"
                path = local if local.is_file() else (APP_ROOT / "config" / "app.example.json")
        config_path = Path(path).expanduser().resolve()
        try:
            raw = json.loads(config_path.read_text(encoding="utf-8"))
        except OSError as exc:
            raise ConfigError(f"cannot read config file: {config_path}: {exc}") from None
        except json.JSONDecodeError as exc:
            raise ConfigError(f"invalid JSON in config file {config_path}: {exc}") from None
        if overrides:
            raw = _deep_merge(raw, overrides)
        return cls.from_dict(raw, config_path=config_path)

    @classmethod
    def from_dict(cls, raw: dict, config_path: Path | None = None) -> "Settings":
        raw = copy.deepcopy(raw)
        paths_base = Path(raw.get("paths_base", APP_ROOT)).expanduser()
        if not paths_base.is_absolute():
            paths_base = (APP_ROOT / paths_base).resolve()
        else:
            paths_base = paths_base.resolve()
        apc = raw.get("apc") or {}
        wav = raw.get("wavmark") or {}
        runtime = raw.get("runtime") or {}
        session = raw.get("session") or {}
        server = raw.get("server") or {}
        lim_raw = raw.get("limits") or {}

        try:
            allowed = lim_raw.get("allowed_audio_extensions")
            if allowed is not None:
                lim_raw = dict(lim_raw)
                lim_raw["allowed_audio_extensions"] = tuple(
                    str(x).lower() if str(x).startswith(".") else "." + str(x).lower()
                    for x in allowed
                )
            limits = Limits(**lim_raw)
        except TypeError as exc:
            raise ConfigError(f"invalid limits configuration: {exc}") from None

        if not (1 <= limits.apc_concurrency <= 16 and 1 <= limits.wavmark_concurrency <= 16):
            raise ConfigError("concurrency limits must be in 1..16")
        if limits.max_upload_bytes <= 0 or limits.apc_max_upload_bytes <= 0 \
                or limits.wavmark_max_upload_bytes <= 0:
            raise ConfigError("upload limits must be positive")
        if limits.apc_timeout_seconds <= 0 or limits.wavmark_timeout_seconds <= 0:
            raise ConfigError("timeouts must be positive")

        runtime_dir = _resolve(paths_base, runtime.get("runtime_dir", ".runtime"))
        models_raw = wav.get("models") or {}
        if not isinstance(models_raw, dict):
            raise ConfigError("wavmark.models must be an object")
        models = {}
        for key, spec in models_raw.items():
            spec = dict(spec or {})
            if "checkpoint" not in spec:
                raise ConfigError(f"wavmark.models.{key}.checkpoint is required")
            models[str(key)] = {
                "display_name": str(spec.get("display_name") or key),
                "description": str(spec.get("description") or ""),
                "checkpoint": _resolve(paths_base, spec["checkpoint"]),
                "sha256": spec.get("sha256"),
                "step": spec.get("step"),
            }

        return cls(
            config_path=(config_path.resolve() if config_path else (APP_ROOT / "config" / "in-memory.json")),
            app_root=APP_ROOT,
            paths_base=paths_base,
            apc_root=_resolve(paths_base, apc.get("root", "../APC")),
            wavmark_root=_resolve(paths_base, wav.get("root", "../WavMark")),
            apc_python=_resolve(paths_base, apc.get("python", "../APC/.venv/bin/python")),
            wavmark_python=_resolve(paths_base, wav.get("python", "../WavMark/.venv/bin/python")),
            runtime_dir=runtime_dir,
            accounts_file=_resolve(paths_base, runtime.get("accounts_file", str(runtime_dir / "accounts.json"))),
            session_secret_file=_resolve(paths_base, runtime.get("session_secret_file", str(runtime_dir / "session_secret"))),
            apc_secret_key_file=_resolve(paths_base, apc.get("secret_key_file", str(runtime_dir / "keys" / "apc_demo.sk"))),
            apc_public_key_file=_resolve(paths_base, apc.get("public_key_file", str(runtime_dir / "keys" / "apc_demo.pk"))),
            cases_data_file=_resolve(paths_base, runtime.get("cases_data_file", "config/cases_data.json")),
            wavmark_models=models,
            limits=limits,
            cookie_name=str(session.get("cookie_name") or "wcp_session"),
            session_ttl_seconds=int(session.get("ttl_seconds") or 8 * 3600),
            cookie_secure=bool(session.get("cookie_secure", False)),
            enable_docs=bool(server.get("enable_docs", True)),
            apc_threads=int(apc.get("threads", 2)),
            wavmark_threads=int(wav.get("threads", 4)),
            wavmark_detection_threshold=float(wav.get("detection_threshold", 0.8)),
            raw=raw,
        )
