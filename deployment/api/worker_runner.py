"""Subprocess bridge from the gateway to isolated APC / WavMark worker scripts."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
from pathlib import Path

from .errors import ApiError
from .settings import Settings

logger = logging.getLogger("deployment.worker")


def _worker_env(settings: Settings, service: str, workdir: Path) -> dict[str, str]:
    env = os.environ.copy()
    threads = settings.apc_threads if service == "apc" else settings.wavmark_threads
    threads = max(1, int(threads))
    cache = settings.runtime_dir / "cache"
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    env.pop("DEPLOYMENT_WORKER_DEBUG", None)
    env.update({
        "XDG_CACHE_HOME": str(cache),
        "NUMBA_CACHE_DIR": str(cache / "numba"),
        "TORCH_HOME": str(cache / "torch"),
        "HF_HOME": str(cache / "huggingface"),
        "CUDA_VISIBLE_DEVICES": "",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
        "PYTHONNOUSERSITE": "1",
        "OMP_NUM_THREADS": str(threads),
        "MKL_NUM_THREADS": str(threads),
        "OPENBLAS_NUM_THREADS": str(threads),
        "NUMEXPR_NUM_THREADS": str(threads),
        "TMPDIR": str(workdir / "tmp"),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
    })
    source = (settings.apc_root / "upstream" / "apcaw-python" / "src" if service == "apc"
              else settings.wavmark_root / "upstream" / "wavmark" / "src")
    env["PYTHONPATH"] = str(source)
    if service == "wavmark":
        env["WAVMARK_ROOT"] = str(settings.wavmark_root)
        env["WAVMARK_TORCH_THREADS"] = str(threads)
    return env


def _kill_process_group(proc: asyncio.subprocess.Process) -> None:
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.kill()
        except ProcessLookupError:
            pass


async def run_worker(settings: Settings, service: str, request_payload: dict,
                     workdir: Path, timeout_seconds: float,
                     request_id: str | None = None) -> dict:
    if service not in ("apc", "wavmark"):
        raise ApiError(500, "INTERNAL_ERROR", "未知的后端服务")
    python = settings.apc_python if service == "apc" else settings.wavmark_python
    script = settings.services_dir / f"{service}_worker.py"
    if not python.is_file():
        raise ApiError(503, "SERVICE_UNAVAILABLE", "后端 Python 环境不可用，请检查部署配置")
    if not script.is_file():
        raise ApiError(503, "SERVICE_UNAVAILABLE", "后端 worker 脚本缺失")
    req_path = Path(workdir) / "request.json"
    resp_path = Path(workdir) / "response.json"
    req_path.write_text(json.dumps(request_payload, ensure_ascii=False), encoding="utf-8")
    env = _worker_env(settings, service, Path(workdir))
    try:
        proc = await asyncio.create_subprocess_exec(
            str(python), "-B", str(script),
            "--request", str(req_path), "--response", str(resp_path),
            cwd=str(workdir), env=env,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            start_new_session=True,
        )
    except OSError:
        raise ApiError(503, "SERVICE_UNAVAILABLE", "无法启动后端处理进程") from None

    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=float(timeout_seconds))
    except asyncio.TimeoutError:
        _kill_process_group(proc)
        try:
            await asyncio.wait_for(proc.wait(), timeout=5.0)
        except asyncio.TimeoutError:
            pass
        logger.warning("worker_timeout service=%s request_id=%s timeout_s=%.1f",
                       service, request_id, timeout_seconds)
        raise ApiError(504, "TIMEOUT", "处理超时，请缩短音频或稍后重试",
                       headers={"Retry-After": "5"}) from None
    except asyncio.CancelledError:
        _kill_process_group(proc)
        raise

    stderr_len = len(stderr or b"")
    if proc.returncode != 0 or not resp_path.is_file():
        logger.error("worker_failed service=%s request_id=%s exit=%s stderr_bytes=%d",
                     service, request_id, proc.returncode, stderr_len)
        if os.environ.get("DEPLOYMENT_WORKER_DEBUG") == "1":
            logger.error("worker_stderr service=%s %s", service,
                         (stderr or b"")[-2000:].decode("utf-8", errors="replace"))
        raise ApiError(500, "SERVICE_ERROR", "后端处理失败，请稍后重试")
    try:
        response = json.loads(resp_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        logger.error("worker_bad_response service=%s request_id=%s stderr_bytes=%d",
                     service, request_id, stderr_len)
        raise ApiError(500, "SERVICE_ERROR", "后端返回了无效结果") from None
    if not isinstance(response, dict):
        raise ApiError(500, "SERVICE_ERROR", "后端返回了无效结果")
    if response.get("status") == "error":
        try:
            status = int(response.get("http_status") or 500)
        except (TypeError, ValueError):
            status = 500
        if status < 400 or status > 599:
            status = 500
        raise ApiError(
            status,
            str(response.get("error_type") or "PROCESSING_ERROR"),
            str(response.get("error_message") or "后端处理失败"),
        )
    if os.environ.get("DEPLOYMENT_WORKER_DEBUG") == "1" and stderr_len:
        logger.warning("worker_stderr service=%s request_id=%s %s", service, request_id,
                       (stderr or b"")[-1000:].decode("utf-8", errors="replace"))
    return response
