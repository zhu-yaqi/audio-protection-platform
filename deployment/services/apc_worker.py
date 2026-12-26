#!/usr/bin/env python3
"""APC service adapter executed with the isolated APC Python environment.

Reuses the official apcaw core API and I/O helpers; it does not implement any
watermarking algorithm.  The private signing key is read only inside this worker
process and is never returned through the response file.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

# Keep numeric libraries conservative before importing NumPy/apcaw.
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
for _var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_var, "2")

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

from apcaw import Options, WB, sign, verify  # noqa: E402
from apcaw.io import (  # noqa: E402
    AudioIOError, quantize_pcm16, read_audio, to_44100, write_pcm16,
)
from apcaw.params import SR  # noqa: E402
from apcaw.payload import (  # noqa: E402
    load_public_key, load_secret_key, public_key,
)
from apcaw.verify import VerifyResult  # noqa: E402

from audio_features import audio_features, snr_db_simple, sanitize_float  # noqa: E402

MAX_MESSAGE_BYTES = 159
DEFAULT_MAX_DURATION_SECONDS = 30.0


class WorkerError(Exception):
    def __init__(self, error_type: str, message: str, http_status: int = 422):
        super().__init__(message)
        self.error_type = error_type
        self.message = message
        self.http_status = int(http_status)


def _load_key_file(path, loader, error_type: str, error_message: str, http_status: int):
    try:
        data = Path(path).read_bytes()
    except OSError:
        raise WorkerError(error_type, error_message, http_status) from None
    try:
        return loader(data)
    except Exception:  # noqa: BLE001 - key parser messages are not echoed to clients
        raise WorkerError(error_type, error_message, http_status) from None


def _input_info(path: str) -> dict:
    info = {"filename_extension": Path(path).suffix.lower() or None}
    try:
        meta = sf.info(path)
        info.update({
            "original_sample_rate": int(meta.samplerate),
            "original_channels": int(meta.channels),
            "original_duration_seconds": round(float(meta.frames) / float(meta.samplerate), 4),
            "original_subtype": str(meta.subtype),
            "original_format": str(meta.format),
        })
    except Exception:  # noqa: BLE001
        pass
    return info


def _normalize_input(input_path: str, max_duration: float):
    notices: list[str] = []
    meta = _input_info(input_path)
    original_duration = meta.get("original_duration_seconds")
    if original_duration is not None and original_duration > max_duration + 1.0:
        raise WorkerError("AUDIO_TOO_LONG", f"音频过长：最长支持 {max_duration:g} 秒", 422)
    try:
        x, sr_in = read_audio(input_path, notices)
        x = to_44100(x, sr_in, notices)
    except AudioIOError:
        raise WorkerError("INVALID_AUDIO", "无法读取音频文件，请上传有效的音频", 422) from None
    except Exception:  # noqa: BLE001
        raise WorkerError("INVALID_AUDIO", "音频解码失败，请检查文件格式与完整性", 422) from None
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 1 or x.size == 0:
        raise WorkerError("INVALID_AUDIO", "音频为空或声道格式无效", 422)
    if not np.isfinite(x).all():
        raise WorkerError("INVALID_AUDIO", "音频包含 NaN/Inf 等无效采样", 422)
    duration = float(x.size) / float(SR)
    if duration > max_duration + 1e-6:
        raise WorkerError("AUDIO_TOO_LONG", f"音频过长：{duration:.2f} 秒，最长支持 {max_duration:g} 秒", 422)
    meta.update({
        "normalized_sample_rate": int(SR),
        "normalized_channels": 1,
        "normalized_samples": int(x.size),
        "normalized_duration_seconds": round(duration, 4),
    })
    return x, meta, notices


def _verify_fields(r: VerifyResult) -> dict:
    msg = r.message
    text = None
    utf8_valid = None
    if msg is not None:
        try:
            text = msg.decode("utf-8")
            utf8_valid = True
        except UnicodeDecodeError:
            text = msg.decode("utf-8", errors="replace")
            utf8_valid = False
    return {
        "verified": bool(r.verified),
        "message": text,
        "message_hex": msg.hex() if msg is not None else None,
        "message_utf8_valid": utf8_valid,
        "channel": r.channel,
        "profile": r.profile,
        "path": r.path,
        "rs_corrected": r.rs_corrected,
        "payload_bits": r.payload_bits,
        "candidates_tried": int(r.candidates_tried),
        "rs_passes": int(r.rs_passes),
        "sig_checks": int(r.sig_checks),
        "reason": str(r.reason or ""),
    }


def _verify_error(r: VerifyResult):
    if r.verified:
        return None, None
    reason = str(r.reason or "")
    low = reason.lower()
    if low.startswith("signature invalid"):
        return "SIGNATURE_INVALID", "签名验证失败：提取到候选，但 Ed25519 签名与公钥不匹配"
    if low.startswith("too short"):
        return "AUDIO_TOO_SHORT", "音频太短，无法承载 APC 最小载荷"
    if "no candidate passed rs decoding" in low or "length field inconsistent" in low:
        return "RS_DECODE_FAILED", "未找到可通过 Reed–Solomon 解码的有效水印候选"
    if "header length invalid" in low:
        return "HEADER_INVALID", "未找到有效水印头，且候选搜索未获得可验证候选"
    return "NOT_VERIFIED", "未通过 APC 验证"


def _signature_status(r: VerifyResult) -> str:
    if r.verified:
        return "valid"
    if str(r.reason or "").lower().startswith("signature invalid"):
        return "invalid"
    return "not_checked"


def _base_audio(x: np.ndarray, meta: dict, notices: list[str]) -> dict:
    out = dict(meta)
    out["peak"] = sanitize_float(np.max(np.abs(x)), 6)
    out["rms"] = sanitize_float(np.sqrt(np.mean(x * x)), 6)
    out["notices"] = list(notices)
    return out


def run_sign(req: dict) -> dict:
    t0 = time.perf_counter()
    message = req.get("message")
    if not isinstance(message, str):
        raise WorkerError("INVALID_MESSAGE", "签名消息必须是 UTF-8 字符串", 422)
    raw_msg = message.encode("utf-8")
    if len(raw_msg) == 0:
        raise WorkerError("INVALID_MESSAGE", "签名消息不能为空", 422)
    if len(raw_msg) > MAX_MESSAGE_BYTES:
        raise WorkerError(
            "MESSAGE_TOO_LONG",
            f"签名消息过长：UTF-8 编码后 {len(raw_msg)} 字节，上限为 {MAX_MESSAGE_BYTES} 字节",
            422,
        )
    if "\x00" in message:
        raise WorkerError("INVALID_MESSAGE", "签名消息不能包含 NUL 字符", 422)

    max_duration = float(req.get("max_duration_seconds") or DEFAULT_MAX_DURATION_SECONDS)
    x, meta, notices = _normalize_input(req["input_path"], max_duration)
    original_path = req["original_wav_path"]
    output_path = req["output_path"]

    # Normalized original WAV for playback / waveform / spectrum comparison.
    write_pcm16(original_path, quantize_pcm16(x), SR)
    orig_back, _ = read_audio(original_path)

    sk = _load_key_file(
        req["secret_key_path"], load_secret_key,
        "SERVICE_KEY_UNAVAILABLE", "服务器签名密钥不可用", 500,
    )
    try:
        y = sign(x, SR, sk, raw_msg, WB, Options())
    except ValueError as exc:
        text = str(exc)
        if "too short" in text.lower():
            raise WorkerError("AUDIO_TOO_SHORT", "音频太短，容量不足以嵌入当前消息", 422) from None
        if "too long" in text.lower():
            raise WorkerError("MESSAGE_TOO_LONG", "签名消息超过 APC 容量上限", 422) from None
        raise WorkerError("SIGN_FAILED", "APC 签名失败，请检查音频与消息", 422) from None
    except Exception:  # noqa: BLE001
        raise WorkerError("SIGN_FAILED", "APC 签名处理失败", 500) from None

    clip_before = int(np.count_nonzero((y < -1.0) | (y > 32767.0 / 32768.0)))
    q = quantize_pcm16(y)
    write_pcm16(output_path, q, SR)
    back, _ = read_audio(output_path)
    pk = public_key(sk)
    try:
        r = verify(back, SR, pk, WB, Options())
    except Exception:  # noqa: BLE001
        r = VerifyResult(False, reason="closed-loop verification error")
    if not (r.verified and r.message == raw_msg):
        try:
            os.unlink(output_path)
        except OSError:
            pass
        raise WorkerError("SIGN_FAILED", "写入后的音频未通过闭环验证，未发布水印文件", 422)

    fields = _verify_fields(r)
    error_type, error_message = None, None
    response = {
        "status": "ok",
        "operation": "sign",
        "sign_status": "signed",
        "closed_loop_verified": True,
        **fields,
        "requested_profile": "wb",
        "profile": r.profile or "wb",
        "signature_status": "valid",
        "error_type": error_type,
        "error_message": error_message,
        "message_length_bytes": len(raw_msg),
        "input_message_utf8_valid": True,
        "audio": {
            "input": _base_audio(x, meta, notices),
            "output": {
                **{k: v for k, v in meta.items() if k in ("normalized_sample_rate", "normalized_channels")},
                "sample_rate": SR,
                "channels": 1,
                "subtype": "PCM_16",
                "samples": int(back.size),
                "duration_seconds": round(back.size / float(SR), 4),
                "clipping_samples": clip_before,
                "bytes": int(Path(output_path).stat().st_size),
            },
        },
        "metrics": {
            "snr_db": snr_db_simple(orig_back, back),
        },
        "visualization": {
            "original": audio_features(orig_back, SR),
            "watermarked": audio_features(back, SR),
        },
        "worker_elapsed_ms": None,
    }
    response["worker_elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return response


def run_verify(req: dict) -> dict:
    t0 = time.perf_counter()
    max_duration = float(req.get("max_duration_seconds") or DEFAULT_MAX_DURATION_SECONDS)
    x, meta, notices = _normalize_input(req["input_path"], max_duration)
    original_path = req["original_wav_path"]
    write_pcm16(original_path, quantize_pcm16(x), SR)
    back, _ = read_audio(original_path)

    pk = _load_key_file(
        req["public_key_path"], load_public_key,
        "INVALID_PUBLIC_KEY",
        "公钥格式无效（支持 32 字节原始公钥、64 位十六进制或 Ed25519 PEM）",
        422,
    )
    t_verify = time.perf_counter()
    try:
        r = verify(back, SR, pk, WB, Options())
    except Exception:  # noqa: BLE001
        raise WorkerError("VERIFY_FAILED", "APC 验证处理失败", 500) from None
    verify_ms = round((time.perf_counter() - t_verify) * 1000.0, 2)

    fields = _verify_fields(r)
    error_type, error_message = _verify_error(r)
    response = {
        "status": "ok",
        "operation": "verify",
        **fields,
        "requested_profile": "wb",
        "profile": r.profile or "wb",
        "signature_status": _signature_status(r),
        "error_type": error_type,
        "error_message": error_message,
        "verify_seconds": round(verify_ms / 1000.0, 6),
        "audio": {
            "input": _base_audio(back, meta, notices),
        },
        "visualization": {
            "input": audio_features(back, SR),
        },
        "worker_elapsed_ms": None,
    }
    response["worker_elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return response


def dispatch(req: dict) -> dict:
    operation = req.get("operation")
    if operation == "sign":
        return run_sign(req)
    if operation == "verify":
        return run_verify(req)
    raise WorkerError("INVALID_OPERATION", "未知的 APC 操作", 400)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True)
    parser.add_argument("--response", required=True)
    args = parser.parse_args(argv)
    started = time.perf_counter()
    try:
        request = json.loads(Path(args.request).read_text(encoding="utf-8"))
        response = dispatch(request)
    except WorkerError as exc:
        response = {
            "status": "error",
            "error_type": exc.error_type,
            "error_message": exc.message,
            "http_status": exc.http_status,
            "worker_elapsed_ms": round((time.perf_counter() - started) * 1000.0, 2),
        }
    except Exception as exc:  # noqa: BLE001
        # Never echo request payloads, keys or filesystem paths to clients/logs.
        print(f"apc_worker unexpected_error={type(exc).__name__}", file=sys.stderr)
        if os.environ.get("DEPLOYMENT_WORKER_DEBUG") == "1":
            traceback.print_exc()
        response = {
            "status": "error",
            "error_type": "APC_INTERNAL_ERROR",
            "error_message": "APC 后端处理失败",
            "http_status": 500,
            "worker_elapsed_ms": round((time.perf_counter() - started) * 1000.0, 2),
        }
    out = Path(args.response)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps(response, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
