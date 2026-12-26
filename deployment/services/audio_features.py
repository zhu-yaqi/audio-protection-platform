"""Shared, dependency-light audio feature helpers for deployment workers.

This module only uses NumPy and the standard library.  It does not implement any
watermarking algorithm; it computes real waveform/spectrum features from the exact
audio arrays produced by the APC and WavMark workers for frontend visualization.
"""
from __future__ import annotations

import math
import wave
from pathlib import Path

import numpy as np

PCM16_SCALE = 32768.0
PCM16_MAX = 32767.0 / 32768.0


def _finite_float(value, digits=6):
    value = float(value)
    if not math.isfinite(value):
        return None
    return round(value, digits)


def waveform_envelope(samples: np.ndarray, points: int = 360) -> dict:
    """Return min/max/RMS envelope arrays for canvas plotting."""
    x = np.asarray(samples, dtype=np.float64).ravel()
    points = max(1, int(points))
    n = int(x.size)
    if n == 0:
        return {"min": [], "max": [], "rms": []}
    starts = (np.arange(points, dtype=np.int64) * n // points).astype(np.int64)
    ends = ((np.arange(points, dtype=np.int64) + 1) * n // points).astype(np.int64)
    starts = np.minimum(starts, n - 1)
    ends = np.maximum(ends, starts + 1)
    ends = np.minimum(ends, n)
    mins, maxs, rmss = [], [], []
    for a, b in zip(starts.tolist(), ends.tolist()):
        seg = x[a:b]
        mins.append(_finite_float(np.min(seg), 5))
        maxs.append(_finite_float(np.max(seg), 5))
        rmss.append(_finite_float(np.sqrt(np.mean(seg * seg)), 5))
    return {"min": mins, "max": maxs, "rms": rmss}


def spectrum_db(samples: np.ndarray, sample_rate: int, bins: int = 128) -> dict:
    """Average magnitude spectrum (dB) over short-time Hann frames, linear bins."""
    x = np.asarray(samples, dtype=np.float64).ravel()
    sr = int(sample_rate)
    bins = max(8, int(bins))
    if x.size == 0 or sr <= 0:
        return {"freq_hz": [], "magnitude_db": []}
    x = x - float(np.mean(x))
    nfft = 2048 if sr > 24000 else 1024
    hop = nfft // 2
    if x.size < nfft:
        x = np.pad(x, (0, nfft - x.size))
    n_frames = 1 + (x.size - nfft) // hop
    # Bound work for very long inputs while still covering the full duration uniformly.
    if n_frames > 512:
        frame_ids = np.linspace(0, n_frames - 1, 512).round().astype(int)
    else:
        frame_ids = np.arange(n_frames, dtype=int)
    window = np.hanning(nfft).astype(np.float64)
    power_acc = np.zeros(nfft // 2 + 1, dtype=np.float64)
    for idx in frame_ids.tolist():
        frame = x[idx * hop: idx * hop + nfft]
        spec = np.fft.rfft(frame * window)
        power_acc += (spec.real * spec.real + spec.imag * spec.imag)
    power_acc /= max(1, len(frame_ids))

    n_rfft = power_acc.size
    edges = np.linspace(0, n_rfft, bins + 1)
    freqs, mags = [], []
    for i in range(bins):
        lo = int(math.floor(edges[i]))
        hi = int(math.ceil(edges[i + 1]))
        lo = min(max(lo, 0), n_rfft - 1)
        hi = min(max(hi, lo + 1), n_rfft)
        p = float(np.mean(power_acc[lo:hi]))
        db = 10.0 * math.log10(max(p, 1e-12))
        center_bin = (lo + hi - 1) / 2.0
        freqs.append(round(center_bin * sr / nfft, 1))
        mags.append(round(db, 2))
    return {"freq_hz": freqs, "magnitude_db": mags}


def audio_features(samples: np.ndarray, sample_rate: int,
                   points: int = 360, bins: int = 128) -> dict:
    x = np.asarray(samples, dtype=np.float64).ravel()
    sr = int(sample_rate)
    peak = _finite_float(np.max(np.abs(x)), 6) if x.size else None
    rms = _finite_float(np.sqrt(np.mean(x * x)), 6) if x.size else None
    return {
        "sample_rate": sr,
        "samples": int(x.size),
        "duration_seconds": round(x.size / float(sr), 4) if sr else None,
        "peak": peak,
        "rms": rms,
        "waveform": waveform_envelope(x, points=points),
        "spectrum": spectrum_db(x, sr, bins=bins),
    }


def snr_db_simple(reference: np.ndarray, test: np.ndarray):
    ref = np.asarray(reference, dtype=np.float64).ravel()
    tst = np.asarray(test, dtype=np.float64).ravel()
    if ref.size != tst.size or ref.size == 0:
        return None
    sig = float(np.sum(ref * ref))
    noise = float(np.sum((ref - tst) ** 2))
    if sig == 0.0 or noise == 0.0:
        return None
    value = 10.0 * math.log10(sig / noise)
    return _finite_float(value, 4)


def write_pcm16_wav(path, samples: np.ndarray, sample_rate: int) -> dict:
    """Write mono PCM16 WAV with the same clipping/rounding policy as apcaw."""
    x = np.asarray(samples, dtype=np.float64).ravel()
    if not np.isfinite(x).all():
        raise ValueError("non-finite samples")
    clipped = int(np.count_nonzero((x < -1.0) | (x > PCM16_MAX)))
    q = np.round(np.clip(x, -1.0, PCM16_MAX) * PCM16_SCALE).astype("<i2")
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sample_rate))
        w.writeframes(q.tobytes())
    return {
        "clipped_samples": clipped,
        "samples": int(q.size),
        "sample_rate": int(sample_rate),
        "channels": 1,
        "subtype": "PCM_16",
        "bytes": int(out.stat().st_size),
    }


def sanitize_float(value, digits=6):
    if value is None:
        return None
    try:
        return _finite_float(value, digits)
    except (TypeError, ValueError):
        return None
