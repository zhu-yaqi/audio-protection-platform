#!/usr/bin/env python3
"""WavMark service adapter executed with the isolated WavMark Python environment.

Reuses the existing model loaders, official low-level inference wrappers, the
project's 10+22-bit long-audio protocol (`embed_repeated`), pattern-similarity
aggregation (`aggregate_candidates`) and BER/SNR/PESQ metrics.  Arbitrary-length
audio is never passed directly to the one-second model.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import sys
import time
import traceback
from pathlib import Path

# Keep numeric libraries conservative before importing NumPy/torch.
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
for _var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_var, "4")

import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402
import torch  # noqa: E402

_DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "WavMark"
ROOT = Path(os.environ.get("WAVMARK_ROOT", str(_DEFAULT_ROOT))).resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.audio import (  # noqa: E402
    mono_mode_for_path, read_audio as wm_read_audio, resample_audio, to_mono,
)
from src.bfd import decode_windows, pattern_similarity  # noqa: E402
from src.long_audio import (  # noqa: E402
    CHUNK_SAMPLES, EUL_SAMPLES, GUARD_SAMPLES, aggregate_candidates, embed_repeated,
)
from src.metrics import ber as wm_ber  # noqa: E402
from src.metrics import pesq_score, snr_db  # noqa: E402
from src.stage06c.eval_model import load_eval_model  # noqa: E402

from audio_features import (  # noqa: E402
    audio_features, sanitize_float, snr_db_simple, write_pcm16_wav,
)

TARGET_SR = 16000
MESSAGE_BITS = 32
PATTERN_BITS = 10
PAYLOAD_BITS = 22
OFFSET_SEARCH_STEP = 800       # 5% EUL, paper BFD step
DEFAULT_DETECTION_THRESHOLD = 0.8
DEFAULT_MAX_DURATION_SECONDS = 30.0

OFFICIAL_SHA256 = "7a3d873d115c2c644685fb4cf109bdb299718296b88c871d3cf1c8e4cbc13144"
CV_SHA256 = "6619237d34f086bb6f36599b2c58559d9d79bc99e9752423f3c4e7b5513e0249"

MODEL_SPECS = {
    "official": {
        "display_name": "Official WavMark",
        "loader_kind": "official",
        "expected_sha256": OFFICIAL_SHA256,
        "require_formal_metadata": False,
        "expected_step": None,
    },
    "wavmark_cv": {
        "display_name": "WavMark-CV Final (step 69350)",
        "loader_kind": "final",
        "expected_sha256": CV_SHA256,
        "require_formal_metadata": True,
        "expected_step": 69350,
    },
}


class WorkerError(Exception):
    def __init__(self, error_type: str, message: str, http_status: int = 422):
        super().__init__(message)
        self.error_type = error_type
        self.message = message
        self.http_status = int(http_status)


def _round(value, digits=4):
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value):
        return None
    return round(value, digits)


def _parse_message(value, required: bool, label: str = "消息"):
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise WorkerError("INVALID_MESSAGE", f"{label}必须为 32 位二进制字符串（仅包含 0/1）", 422)
        return None
    if not isinstance(value, str):
        raise WorkerError("INVALID_MESSAGE", f"{label}必须为 32 位二进制字符串", 422)
    bits = "".join(value.split())
    if len(bits) != MESSAGE_BITS or any(ch not in "01" for ch in bits):
        raise WorkerError("INVALID_MESSAGE", f"{label}必须恰好为 32 位，仅包含 0 和 1", 422)
    return np.array([int(ch) for ch in bits], dtype=np.int32)


def _bits_str(bits) -> str:
    return "".join(str(int(b)) for b in np.asarray(bits).ravel()[:MESSAGE_BITS])


def _message_obj(bits: np.ndarray) -> dict:
    s = _bits_str(bits)
    return {
        "bits": s,
        "pattern": s[:PATTERN_BITS],
        "payload": s[PATTERN_BITS:],
        "length_bits": MESSAGE_BITS,
    }


def _load_model(req: dict) -> tuple[object, dict]:
    key = str(req.get("model") or "").strip().lower()
    if key not in MODEL_SPECS:
        raise WorkerError("INVALID_MODEL", "不支持的模型，请选择 official 或 wavmark_cv", 422)
    spec = MODEL_SPECS[key]
    path = Path(str(req.get("model_path") or ""))
    if not req.get("model_path") or not path.is_file():
        raise WorkerError("MODEL_UNAVAILABLE", "所选模型权重文件不可用", 503)
    expected_sha = req.get("expected_sha256") or spec["expected_sha256"]
    try:
        model = load_eval_model(
            spec["loader_kind"], checkpoint_path=str(path), device="cpu",
            expected_sha256=expected_sha,
            require_formal_metadata=spec["require_formal_metadata"],
        )
    except Exception as exc:  # noqa: BLE001
        print(f"wavmark_worker model_load_error={type(exc).__name__}", file=sys.stderr)
        if os.environ.get("DEPLOYMENT_WORKER_DEBUG") == "1":
            traceback.print_exc()
        raise WorkerError("MODEL_LOAD_FAILED", "模型加载或权重校验失败", 503) from None
    if spec["expected_step"] is not None and getattr(model, "step", None) != spec["expected_step"]:
        raise WorkerError("MODEL_LOAD_FAILED", "模型步数不符合 WavMark-CV Final step 69350 要求", 503)
    desc = model.describe()
    meta = {
        "key": key,
        "display_name": spec["display_name"],
        "loader_kind": spec["loader_kind"],
        "parameters": int(desc.get("parameters") or 0),
        "checkpoint_sha256": desc.get("checkpoint_sha256"),
        "checkpoint_step": desc.get("checkpoint_step"),
        "checkpoint_stage": desc.get("checkpoint_stage_field"),
        "protocol_version": desc.get("protocol_version"),
        "device": "cpu",
        "dtype": "float32",
        "segment_samples": int(desc.get("segment_samples") or EUL_SAMPLES),
        "message_bits": int(desc.get("message_bits") or MESSAGE_BITS),
        "binarize_rule": desc.get("binarize_rule") or "decoded >= 0.5",
    }
    return model, meta


def _ffmpeg_bin():
    installed = shutil.which("ffmpeg")
    if installed:
        return installed
    candidate = ROOT / ".cache" / "tools" / "ffmpeg" / "ffmpeg"
    return str(candidate) if candidate.is_file() else None


def _normalize_input(input_path: str, max_duration: float):
    notices: list[str] = []
    original_sr = None
    original_channels = None
    original_duration = None
    try:
        info = sf.info(input_path)
        original_sr = int(info.samplerate)
        original_channels = int(info.channels)
        original_duration = round(float(info.frames) / float(info.samplerate), 4)
    except Exception:  # noqa: BLE001
        pass
    if original_duration is not None and original_duration > max_duration + 1.0:
        raise WorkerError("AUDIO_TOO_LONG", f"音频过长：最长支持 {max_duration:g} 秒", 422)
    mode = mono_mode_for_path(input_path)
    try:
        data, sr_in, reader = wm_read_audio(input_path, ffmpeg_bin=_ffmpeg_bin())
        data = to_mono(data, mode=mode)
        data, resample_method = resample_audio(data, sr_in, TARGET_SR)
    except Exception:  # noqa: BLE001
        raise WorkerError("INVALID_AUDIO", "音频解码失败，请上传有效的常见音频格式文件", 422) from None
    x = np.asarray(data, dtype=np.float64).ravel()
    if x.size == 0 or not np.isfinite(x).all():
        raise WorkerError("INVALID_AUDIO", "音频为空或包含 NaN/Inf 等无效采样", 422)
    peak = float(np.max(np.abs(x)))
    if peak > 1.0:
        x = np.clip(x, -1.0, 1.0)
        notices.append(f"输入峰值 {peak:.4f} 超出 [-1, 1]，已按 PCM16 范围裁剪")
    n = int(x.size)
    duration = n / float(TARGET_SR)
    if n < EUL_SAMPLES:
        raise WorkerError(
            "AUDIO_TOO_SHORT",
            f"音频过短：{duration:.3f} 秒；WavMark 至少需要 1.0 秒（16 kHz 下 16000 采样）",
            422,
        )
    if duration > max_duration + 1e-6:
        raise WorkerError("AUDIO_TOO_LONG", f"音频过长：{duration:.2f} 秒，最长支持 {max_duration:g} 秒", 422)
    meta = {
        "original_sample_rate": original_sr,
        "original_channels": original_channels,
        "original_duration_seconds": original_duration,
        "normalized_sample_rate": TARGET_SR,
        "normalized_channels": 1,
        "normalized_samples": n,
        "normalized_duration_seconds": round(duration, 4),
        "reader": reader,
        "mono_mode": mode,
        "resample_method": resample_method,
        "notices": notices,
    }
    return x, meta


def _read_pcm16(path: Path):
    data, sr = sf.read(str(path), dtype="float64", always_2d=False)
    return np.asarray(data, dtype=np.float64).ravel(), int(sr)


def decode_long_audio(signal: np.ndarray, model, reference_bits=None,
                      detection_threshold: float = DEFAULT_DETECTION_THRESHOLD,
                      batch_size: int = 8) -> dict:
    """Bounded long-audio decoding for the web service.

    Uses the encoding chunk lattice (1 s EUL + 100 ms guard; 1.0-1.1 s single
    chunk uses no guard), decodes grid windows, and when a reference message is
    supplied performs a bounded 5%-EUL offset search over the first chunk if the
    lattice does not produce a perfect 10-bit pattern match.  Aggregation uses
    the existing `aggregate_candidates` paper_best rule.  This is not the full
    offline BFD scan over every window, which is prohibitively slow on CPU.
    """
    t0 = time.perf_counter()
    x = np.asarray(signal, dtype=np.float64).ravel()
    n = int(x.size)
    if n < EUL_SAMPLES:
        raise WorkerError("AUDIO_TOO_SHORT", "音频过短：WavMark 至少需要 1.0 秒音频", 422)

    single_chunk_no_guard = n < CHUNK_SAMPLES
    decode_calls = 0

    def grid_positions(offset: int):
        if single_chunk_no_guard:
            return [0] if offset == 0 else []
        return list(range(int(offset), n - EUL_SAMPLES + 1, CHUNK_SAMPLES))

    def decode_positions(positions):
        nonlocal decode_calls
        decode_calls += len(positions)
        return decode_windows(x, positions, model, batch_size=batch_size)

    positions = grid_positions(0)
    bits, logits = decode_positions(positions)
    offset_used = 0
    offset_search_performed = False
    offset_search_windows = 0

    if reference_bits is not None:
        pattern = np.asarray(reference_bits, dtype=np.int32).ravel()[:PATTERN_BITS]
        sims = np.array([pattern_similarity(b, pattern) for b in bits], dtype=np.float64)
        if float(sims.max()) < 1.0 and not single_chunk_no_guard:
            max_offset = min(CHUNK_SAMPLES, n - EUL_SAMPLES + 1)
            search_offsets = list(range(0, max_offset, OFFSET_SEARCH_STEP))
            if len(search_offsets) > 1:
                offset_search_performed = True
                offset_search_windows = len(search_offsets)
                sbits, _ = decode_positions(search_offsets)
                ref_full = np.asarray(reference_bits, dtype=np.int32).ravel()[:MESSAGE_BITS]
                best_j, best_score, best_offset = 0, None, 0
                for j, (off, cand_bits) in enumerate(zip(search_offsets, sbits)):
                    psim = float(pattern_similarity(cand_bits, pattern))
                    fsim = float(np.mean(np.asarray(cand_bits[:MESSAGE_BITS]) == ref_full))
                    score = (psim, fsim)
                    if best_score is None or score > best_score:
                        best_score, best_j, best_offset = score, j, off
                if best_offset != 0 and best_score is not None and best_score[0] >= float(sims.max()):
                    new_positions = grid_positions(best_offset)
                    if new_positions:
                        positions = new_positions
                        offset_used = int(best_offset)
                        bits, logits = decode_positions(positions)
                        sims = np.array([pattern_similarity(b, pattern) for b in bits], dtype=np.float64)
        agg, agg_info = aggregate_candidates(bits, sims, method="best")
        if agg is None:
            raise WorkerError("DECODE_FAILED", "未能聚合出解码消息", 422)
        decoded_bits = np.asarray(agg, dtype=np.int32).ravel()[:MESSAGE_BITS]
        best_sim = float(sims.max())
        detected = bool(best_sim >= float(detection_threshold))
        decode_status = "ok" if detected else "low_confidence"
        warning = None if detected else (
            f"模式匹配度 {best_sim:.2f} 低于阈值 {detection_threshold:.2f}，未检测到可靠水印"
        )
        ber_res = wm_ber(reference_bits, decoded_bits)
        metrics = {
            "ber_status": ber_res.get("status"),
            "bit_errors": ber_res.get("bit_errors"),
            "bit_count": int(ber_res.get("bit_count") or MESSAGE_BITS),
            "ber_ratio": _round(ber_res.get("ber_ratio"), 6),
            "ber_percent": _round(ber_res.get("ber_percent"), 4),
            "exact_match": ber_res.get("exact_match"),
            "exact_rate": (1.0 if ber_res.get("exact_match") else 0.0)
            if ber_res.get("exact_match") is not None else None,
            "reference_provided": True,
            "best_pattern_similarity": _round(best_sim, 4),
            "detection_threshold": float(detection_threshold),
        }
    else:
        agg, agg_info = aggregate_candidates(bits, np.ones(len(bits), dtype=np.float64), method="best")
        if agg is None:
            raise WorkerError("DECODE_FAILED", "未能聚合出解码消息", 422)
        decoded_bits = np.asarray(agg, dtype=np.int32).ravel()[:MESSAGE_BITS]
        best_sim = None
        detected = None
        decode_status = "unverified"
        warning = "未提供参考消息：已输出聚合解码结果，但无法校验 pattern 置信度与 BER/Exact Rate"
        metrics = {
            "ber_status": "not_applicable",
            "bit_errors": None,
            "bit_count": MESSAGE_BITS,
            "ber_ratio": None,
            "ber_percent": None,
            "exact_match": None,
            "exact_rate": None,
            "reference_provided": False,
            "best_pattern_similarity": None,
            "detection_threshold": float(detection_threshold),
        }

    selected = [int(i) for i in (agg_info.get("selected_indices") or []) if 0 <= int(i) < len(positions)]
    selected_positions = [int(positions[i]) for i in selected]
    first_pos = selected_positions[0] if selected_positions else None
    decoded_bits_list = decoded_bits.tolist()
    decoded_str = _bits_str(decoded_bits)
    return {
        "decode_status": decode_status,
        "watermark_detected": detected,
        "decoded": {
            "message": decoded_str,
            "pattern": decoded_str[:PATTERN_BITS],
            "payload": decoded_str[PATTERN_BITS:],
            "bits": decoded_bits_list,
        },
        "metrics": metrics,
        "details": {
            "aggregation": "paper_best",
            "reference_provided": reference_bits is not None,
            "windows_in_grid": len(positions),
            "windows_decoded_total": int(decode_calls),
            "selected_windows": selected,
            "selected_positions_samples": selected_positions,
            "selected_count": len(selected_positions),
            "position_samples": first_pos,
            "position_seconds": _round(first_pos / float(TARGET_SR), 4) if first_pos is not None else None,
            "offset_samples": int(offset_used),
            "offset_search_performed": bool(offset_search_performed),
            "offset_search_windows": int(offset_search_windows),
            "offset_search_step_samples": OFFSET_SEARCH_STEP,
            "pattern_bits": PATTERN_BITS,
            "payload_bits": PAYLOAD_BITS,
            "single_chunk_no_guard": bool(single_chunk_no_guard),
            "decode_seconds": round(time.perf_counter() - t0, 4),
        },
        "warning": warning,
    }


def _encode_warning(info: dict) -> str | None:
    if int(info.get("skipped_segments") or 0) > 0:
        return (
            f"{int(info.get('skipped_segments'))} 个片段因首遍 SNR 低于 "
            f"{info.get('snr_min_db')} dB 被协议跳过，未覆盖部分保持原样"
        )
    return None


def run_encode(req: dict) -> dict:
    t0 = time.perf_counter()
    bits = _parse_message(req.get("message"), required=True, label="消息")
    max_duration = float(req.get("max_duration_seconds") or DEFAULT_MAX_DURATION_SECONDS)
    threshold = float(req.get("detection_threshold") or DEFAULT_DETECTION_THRESHOLD)
    host, meta = _normalize_input(req["input_path"], max_duration)
    original_wav = Path(req["original_wav_path"])
    output_wav = Path(req["output_path"])
    original_info = write_pcm16_wav(original_wav, host, TARGET_SR)
    host_viz, _ = _read_pcm16(original_wav)

    model, model_meta = _load_model(req)
    n = int(host.size)
    # The standard protocol needs 1 s EUL + 100 ms guard.  For a single 1.0-1.1 s
    # fragment there is no following chunk, so guard=0 lets the official long-audio
    # function encode exactly one EUL; any sub-second remainder is left untouched.
    guard = 0 if n < CHUNK_SAMPLES else GUARD_SAMPLES
    t_embed = time.perf_counter()
    try:
        wm, info = embed_repeated(
            host, bits, model,
            eul_samples=EUL_SAMPLES, guard_samples=guard,
            snr_min_db=20.0, max_snr_db=38.0,
            repeat_rule="paper_gt", max_extra_encodes=10, skip_below_min=True,
        )
    except ValueError as exc:
        raise WorkerError("ENCODE_FAILED", f"水印嵌入失败：{exc}", 422) from None
    except Exception as exc:  # noqa: BLE001
        print(f"wavmark_worker encode_error={type(exc).__name__}", file=sys.stderr)
        raise WorkerError("ENCODE_FAILED", "水印嵌入处理失败", 500) from None
    embed_seconds = round(time.perf_counter() - t_embed, 4)

    wm = np.asarray(wm, dtype=np.float64).ravel()
    if wm.size != host.size or not np.isfinite(wm).all():
        raise WorkerError("ENCODE_FAILED", "模型输出形状或数值无效", 500)
    encoded_segments = int(info.get("encoded_segments") or 0)
    if encoded_segments <= 0:
        raise WorkerError(
            "ENCODE_SKIPPED_LOW_SNR",
            "所有片段首遍 SNR 均低于协议阈值 20 dB，未生成含水印音频（静音或极低能量音频）",
            422,
        )
    output_info = write_pcm16_wav(output_wav, wm, TARGET_SR)
    wm_back, back_sr = _read_pcm16(output_wav)
    if back_sr != TARGET_SR or wm_back.size != host.size:
        raise WorkerError("ENCODE_FAILED", "输出 WAV 读写校验失败", 500)

    snr_res = snr_db(host, wm)
    pesq_res = pesq_score(host, wm, sample_rate=TARGET_SR, mode="wb")
    try:
        roundtrip = decode_long_audio(wm_back, model, reference_bits=bits,
                                      detection_threshold=threshold)
    except WorkerError:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"wavmark_worker roundtrip_error={type(exc).__name__}", file=sys.stderr)
        roundtrip = {
            "decode_status": "failed",
            "watermark_detected": None,
            "decoded": None,
            "metrics": {
                "ber_status": "decode_failed", "bit_errors": None, "bit_count": MESSAGE_BITS,
                "ber_ratio": None, "ber_percent": None, "exact_match": None, "exact_rate": None,
                "reference_provided": True, "best_pattern_similarity": None,
                "detection_threshold": threshold,
            },
            "details": {"decode_seconds": None},
            "warning": "闭环解码失败；水印音频已生成，但请以下载后的实际解码结果为准",
        }

    warnings = []
    enc_warn = _encode_warning(info)
    if enc_warn:
        warnings.append(enc_warn)
    if roundtrip.get("warning"):
        warnings.append(roundtrip["warning"])

    segments = []
    for seg in info.get("segments") or []:
        segments.append({
            "index": seg.get("index"),
            "start_seconds": _round(seg.get("start_seconds"), 4),
            "encoded": bool(seg.get("encoded")),
            "skipped": bool(seg.get("skipped")),
            "encode_calls": seg.get("encode_calls"),
            "repeats": seg.get("repeats"),
            "first_pass_snr_db": _round(seg.get("first_pass_snr_db"), 3),
            "final_snr_db": _round(seg.get("final_snr_db"), 3),
            "reason": seg.get("reason"),
        })
    tail_samples = int(info.get("tail_samples_unwatermarked") or 0)
    tail_seconds = round(tail_samples / float(TARGET_SR), 4)
    watermarked_samples = encoded_segments * EUL_SAMPLES
    protocol = {
        "name": "wavmark_long_audio_paper10_22",
        "description": "10-bit pattern + 22-bit payload; 1 s EUL; 100 ms guard; SNR repeat control",
        "message_pattern_bits": PATTERN_BITS,
        "message_payload_bits": PAYLOAD_BITS,
        "eul_samples": EUL_SAMPLES,
        "guard_samples": int(guard),
        "chunk_samples": EUL_SAMPLES + int(guard),
        "n_chunks": int(info.get("n_chunks") or 0),
        "encoded_segments": encoded_segments,
        "skipped_segments": int(info.get("skipped_segments") or 0),
        "tail_samples_unwatermarked": tail_samples,
        "tail_seconds_unwatermarked": tail_seconds,
        "watermarked_eul_samples": int(watermarked_samples),
        "coverage_ratio": _round(watermarked_samples / float(n), 6),
        "snr_min_db": float(info.get("snr_min_db") or 20.0),
        "max_snr_db": float(info.get("max_snr_db") or 38.0),
        "repeat_rule": info.get("repeat_rule") or "paper_gt",
        "max_extra_encodes": int(info.get("max_extra_encodes") or 10),
        "single_fragment_no_guard": bool(n < CHUNK_SAMPLES),
        "segments": segments,
    }
    rt_metrics = roundtrip.get("metrics") or {}
    metrics = {
        "ber_status": rt_metrics.get("ber_status"),
        "bit_errors": rt_metrics.get("bit_errors"),
        "bit_count": MESSAGE_BITS,
        "ber_ratio": rt_metrics.get("ber_ratio"),
        "ber_percent": rt_metrics.get("ber_percent"),
        "exact_match": rt_metrics.get("exact_match"),
        "exact_rate": rt_metrics.get("exact_rate"),
        "best_pattern_similarity": rt_metrics.get("best_pattern_similarity"),
        "detection_threshold": threshold,
        "snr_db": _round(snr_res.get("snr_db"), 4),
        "snr_status": snr_res.get("status"),
        "snr_reason": snr_res.get("reason"),
        "pesq": _round(pesq_res.get("pesq"), 4),
        "pesq_status": pesq_res.get("status"),
        "pesq_reason": pesq_res.get("reason"),
    }
    response = {
        "status": "ok",
        "operation": "encode",
        "model": model_meta,
        "message": _message_obj(bits),
        "protocol": protocol,
        "decode": roundtrip,
        "metrics": metrics,
        "warnings": warnings,
        "warning": warnings[0] if warnings else None,
        "audio": {
            "input": dict(meta),
            "output": {
                "sample_rate": TARGET_SR,
                "channels": 1,
                "subtype": "PCM_16",
                "samples": int(wm_back.size),
                "duration_seconds": round(wm_back.size / float(TARGET_SR), 4),
                "bytes": int(output_wav.stat().st_size),
                "clipping_samples": int(output_info.get("clipped_samples") or 0),
            },
        },
        "timing": {
            "embed_seconds": embed_seconds,
            "roundtrip_decode_seconds": (roundtrip.get("details") or {}).get("decode_seconds"),
        },
        "visualization": {
            "original": audio_features(host_viz, TARGET_SR),
            "watermarked": audio_features(wm_back, TARGET_SR),
        },
        "worker_elapsed_ms": None,
    }
    response["worker_elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return response


def run_decode(req: dict) -> dict:
    t0 = time.perf_counter()
    reference_bits = _parse_message(req.get("message"), required=False, label="参考消息")
    max_duration = float(req.get("max_duration_seconds") or DEFAULT_MAX_DURATION_SECONDS)
    threshold = float(req.get("detection_threshold") or DEFAULT_DETECTION_THRESHOLD)
    x, meta = _normalize_input(req["input_path"], max_duration)
    original_wav = Path(req["original_wav_path"])
    write_pcm16_wav(original_wav, x, TARGET_SR)
    viz_audio, _ = _read_pcm16(original_wav)

    model, model_meta = _load_model(req)
    try:
        decoded = decode_long_audio(x, model, reference_bits=reference_bits,
                                    detection_threshold=threshold)
    except WorkerError:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"wavmark_worker decode_error={type(exc).__name__}", file=sys.stderr)
        raise WorkerError("DECODE_FAILED", "水印解码处理失败", 500) from None

    metrics = dict(decoded.get("metrics") or {})
    metrics.update({
        "snr_db": None,
        "snr_status": "not_applicable",
        "snr_reason": "decode_response_has_no_original_host",
        "pesq": None,
        "pesq_status": "not_applicable",
        "pesq_reason": "decode_response_has_no_original_host",
    })
    warning = decoded.get("warning")
    response = {
        "status": "ok",
        "operation": "decode",
        "model": model_meta,
        "reference_provided": reference_bits is not None,
        "reference_message": _message_obj(reference_bits) if reference_bits is not None else None,
        "decoded": decoded.get("decoded"),
        "decode_status": decoded.get("decode_status"),
        "watermark_detected": decoded.get("watermark_detected"),
        "metrics": metrics,
        "decode_details": decoded.get("details"),
        "warnings": [warning] if warning else [],
        "warning": warning,
        "audio": {
            "input": dict(meta),
        },
        "visualization": {
            "input": audio_features(viz_audio, TARGET_SR),
        },
        "worker_elapsed_ms": None,
    }
    response["worker_elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return response


def dispatch(req: dict) -> dict:
    operation = req.get("operation")
    if operation == "encode":
        return run_encode(req)
    if operation == "decode":
        return run_decode(req)
    raise WorkerError("INVALID_OPERATION", "未知的 WavMark 操作", 400)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True)
    parser.add_argument("--response", required=True)
    args = parser.parse_args(argv)
    started = time.perf_counter()
    try:
        threads = int(os.environ.get("WAVMARK_TORCH_THREADS", "4"))
        torch.set_num_threads(max(1, threads))
    except Exception:  # noqa: BLE001
        pass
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
        print(f"wavmark_worker unexpected_error={type(exc).__name__}", file=sys.stderr)
        if os.environ.get("DEPLOYMENT_WORKER_DEBUG") == "1":
            traceback.print_exc()
        response = {
            "status": "error",
            "error_type": "WAVMARK_INTERNAL_ERROR",
            "error_message": "WavMark 后端处理失败",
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
