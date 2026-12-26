"""Metrics for Stage 03: BER, SNR and PESQ with explicit failure states."""

from __future__ import annotations

import numpy as np


def ber(message, decoded):
    m = np.asarray(message).astype(np.int64).ravel()
    d = np.asarray(decoded).astype(np.int64).ravel()
    if m.size != d.size:
        return {
            "status": "metric_failed",
            "reason": "length_mismatch",
            "bit_errors": None,
            "bit_count": int(m.size),
            "ber_ratio": None,
            "ber_percent": None,
            "exact_match": None,
        }
    errors = int(np.sum(m != d))
    ratio = float(errors / m.size) if m.size else None
    return {
        "status": "ok",
        "bit_errors": errors,
        "bit_count": int(m.size),
        "ber_ratio": ratio,
        "ber_percent": None if ratio is None else float(100.0 * ratio),
        "exact_match": bool(errors == 0),
    }


def snr_db(original, watermarked):
    x = np.asarray(original, dtype=np.float64).ravel()
    y = np.asarray(watermarked, dtype=np.float64).ravel()
    if x.size != y.size:
        return {"status": "metric_failed", "reason": "length_mismatch", "snr_db": None}
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        return {"status": "metric_failed", "reason": "non_finite", "snr_db": None}
    signal_energy = float(np.sum(x ** 2))
    residual_energy = float(np.sum((x - y) ** 2))
    if signal_energy == 0.0:
        return {"status": "undefined", "reason": "zero_host_energy", "snr_db": None,
                "signal_energy": 0.0, "residual_energy": residual_energy}
    if residual_energy == 0.0:
        return {"status": "ok", "reason": "zero_residual", "snr_db": float("inf"),
                "signal_energy": signal_energy, "residual_energy": 0.0}
    value = float(10.0 * np.log10(signal_energy / residual_energy))
    return {"status": "ok", "reason": None, "snr_db": value,
            "signal_energy": signal_energy, "residual_energy": residual_energy}


def pesq_score(reference, degraded, sample_rate=16000, mode="wb"):
    ref = np.asarray(reference, dtype=np.float64).ravel()
    deg = np.asarray(degraded, dtype=np.float64).ravel()
    if ref.size != deg.size:
        return {"status": "metric_failed", "reason": "length_mismatch", "pesq": None}
    if ref.size < int(0.25 * sample_rate):
        return {"status": "invalid", "reason": "too_short", "pesq": None}
    if not np.isfinite(ref).all() or not np.isfinite(deg).all():
        return {"status": "metric_failed", "reason": "non_finite", "pesq": None}
    if float(np.sum(ref ** 2)) == 0.0:
        return {"status": "undefined", "reason": "zero_host_energy", "pesq": None}
    try:
        from pesq import pesq as _pesq
        value = float(_pesq(int(sample_rate), ref, deg, mode))
        if not np.isfinite(value):
            return {"status": "metric_failed", "reason": "non_finite_result", "pesq": None}
        return {"status": "ok", "reason": None, "pesq": value}
    except Exception as exc:  # noqa: BLE001
        return {"status": "metric_failed", "reason": "exception:%r" % (exc,), "pesq": None}
