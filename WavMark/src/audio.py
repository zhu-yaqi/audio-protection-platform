"""Audio I/O, resampling and segmentation helpers (Stage 03)."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from .utils import ensure_dir, stable_seed

TARGET_SR = 16000
SEGMENT_SAMPLES = 16000
PREPROCESSING_VERSION = "stage03-v1"
PREPROCESSING_VERSION_V2 = "stage03d-v2"


def mono_mode_for_path(path):
    """Official-compatible channel policy.

    Upstream read_as_single_channel_16k decodes MP3 with librosa.load (mono =
    channel mean) and WAV/FLAC with soundfile.read + first channel.
    """
    return "average" if str(path).lower().endswith(".mp3") else "first"


def read_audio(path, ffmpeg_bin=None):
    """Read an audio file as float64 mono-ready samples.

    Tries soundfile first; falls back to FFmpeg decoding for formats that
    libsndfile cannot read (e.g. some MP3 builds), writing a temporary float32
    WAV under the process TMPDIR.
    """
    path = str(path)
    try:
        data, sr = sf.read(path, always_2d=False)
        return np.asarray(data), int(sr), "soundfile"
    except Exception as first_error:  # noqa: BLE001
        if ffmpeg_bin is None or not os.path.exists(ffmpeg_bin):
            raise RuntimeError("soundfile failed and no FFmpeg fallback: %r" % (first_error,))
        tmp_dir = os.environ.get("TMPDIR", tempfile.gettempdir())
        ensure_dir(tmp_dir)
        fd, tmp_wav = tempfile.mkstemp(suffix=".wav", dir=tmp_dir)
        os.close(fd)
        try:
            cmd = [ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
                   "-i", path, "-ac", "1", "-c:a", "pcm_f32le", tmp_wav]
            subprocess.run(cmd, check=True, capture_output=True)
            data, sr = sf.read(tmp_wav, always_2d=False)
            return np.asarray(data), int(sr), "ffmpeg"
        finally:
            if os.path.exists(tmp_wav):
                os.unlink(tmp_wav)


def to_mono(data, mode="first"):
    data = np.asarray(data)
    if data.ndim == 1:
        return data
    if data.ndim == 2:
        if mode == "first":
            return data[:, 0]
        if mode == "average":
            return data.mean(axis=1)
        raise ValueError("Unsupported mono mode: %s" % mode)
    raise ValueError("Unsupported audio shape: %s" % (data.shape,))


def resample_audio(data, orig_sr, target_sr=TARGET_SR):
    data = np.asarray(data, dtype=np.float64)
    if int(orig_sr) == int(target_sr):
        return data.copy(), "none"
    import resampy
    y = resampy.resample(data, int(orig_sr), int(target_sr), filter="kaiser_best")
    return np.asarray(y, dtype=np.float64), "resampy_kaiser_best"


def deterministic_start(length, seed, sample_id):
    if length < SEGMENT_SAMPLES:
        return None
    rng = np.random.default_rng(stable_seed(sample_id, seed, "segment_start"))
    return int(rng.integers(0, length - SEGMENT_SAMPLES + 1))


def make_segment(data, sr, seed, sample_id, ffmpeg_bin=None, mono_mode="first"):
    data = to_mono(data, mode=mono_mode)
    data, method = resample_audio(data, sr, TARGET_SR)
    start = deterministic_start(len(data), seed, sample_id)
    if start is None:
        return None, {"reason": "too_short_after_resample", "length": len(data),
                      "resample_method": method}
    seg = np.asarray(data[start:start + SEGMENT_SAMPLES], dtype=np.float64)
    info = {
        "segment_start_sample": start,
        "segment_end_sample": start + SEGMENT_SAMPLES,
        "segment_start_seconds": start / TARGET_SR,
        "segment_end_seconds": (start + SEGMENT_SAMPLES) / TARGET_SR,
        "resample_method": method,
    }
    return seg, info


def audio_stats(data):
    x = np.asarray(data, dtype=np.float64)
    if x.size == 0:
        return {"rms": None, "peak": None, "silent": True, "all_zero": True, "finite": True}
    finite = bool(np.isfinite(x).all())
    if not finite:
        return {"rms": None, "peak": None, "silent": True, "all_zero": False, "finite": False}
    rms = float(np.sqrt(np.mean(x ** 2)))
    peak = float(np.max(np.abs(x)))
    return {
        "rms": rms,
        "peak": peak,
        "silent": bool(rms < 1e-6),
        "all_zero": bool(peak == 0.0),
        "finite": finite,
    }


def write_float_wav(path, data, sr=TARGET_SR):
    ensure_dir(Path(path).parent)
    sf.write(str(path), np.asarray(data, dtype=np.float32), sr, subtype="FLOAT", format="WAV")


def read_float_wav(path):
    data, sr = sf.read(str(path), always_2d=False)
    return np.asarray(data, dtype=np.float64), int(sr)
