"""Brute-force Detection (BFD) for long audio (Stage 05 development).

Paper (Sec. 5.2): slide a 1-s window with a 5% EUL step (800 samples at 16 kHz),
compute the pattern similarity of each decode, and select the highest-similarity
result; BER is computed on the 22-bit payload. The official code instead requires
an exact 16-bit pattern match and averages all exact matches. Both are implemented
and must be reported separately.

Unpublished details are reproduction_choice: similarity metric (pattern bit
agreement), tie handling (mean of tied candidates then threshold), window end
inclusion, and failure return.
"""

from __future__ import annotations

import numpy as np

from .long_audio import aggregate_candidates

EUL_SAMPLES = 16000
DEFAULT_STEP = 800          # 50 ms = 5% EUL at 16 kHz
DEFAULT_BATCH = 10


def window_positions(length, eul_samples=EUL_SAMPLES, step=DEFAULT_STEP):
    """Inclusive window starts; the last window may end exactly at the signal end."""
    length = int(length)
    eul = int(eul_samples)
    if length < eul:
        return []
    return list(range(0, length - eul + 1, int(step)))


def pattern_similarity(decoded_bits, pattern_bits):
    d = np.asarray(decoded_bits, dtype=np.int32).ravel()
    p = np.asarray(pattern_bits, dtype=np.int32).ravel()
    if d.size < p.size:
        raise ValueError("decoded bits shorter than pattern")
    return float(np.mean(d[:p.size] == p))


def decode_windows(signal, positions, model, eul_samples=EUL_SAMPLES,
                   batch_size=DEFAULT_BATCH):
    x = np.asarray(signal, dtype=np.float64).ravel()
    eul = int(eul_samples)
    if not positions:
        return np.zeros((0, 32), dtype=np.int32), np.zeros(0, dtype=np.float64)
    windows = np.stack([x[p:p + eul] for p in positions]).astype(np.float32)
    logits = model.batch_decode(windows, batch_size=batch_size)
    bits = (np.asarray(logits) >= 0.5).astype(np.int32)
    return bits, np.asarray(logits, dtype=np.float64)


def decode_bfd(signal, pattern_bits, payload_bits, model, eul_samples=EUL_SAMPLES,
               step=DEFAULT_STEP, batch_size=DEFAULT_BATCH, method="paper_best",
               threshold=None):
    """Run BFD and return the selected payload and localization info."""
    pattern = np.asarray(pattern_bits, dtype=np.int32).ravel()
    n_payload = int(payload_bits)
    signal = np.asarray(signal, dtype=np.float64).ravel()
    positions = window_positions(signal.size, eul_samples, step)
    bits, logits = decode_windows(signal, positions, model, eul_samples, batch_size)
    if bits.shape[0] == 0:
        return {"status": "failure", "failure": True, "reason": "signal_too_short",
                "payload_bits": None, "position": None, "n_windows": 0,
                "method": method}
    similarities = np.array([pattern_similarity(b, pattern) for b in bits])
    agg_map = {"paper_best": "best", "official_exact": "official_exact",
               "top_k": "top_k", "best": "best"}
    if method not in agg_map:
        raise ValueError("unknown BFD method: %s" % method)
    agg, agg_info = aggregate_candidates(bits, similarities,
                                         method=agg_map[method],
                                         threshold=threshold)
    if agg is None:
        return {"status": "failure", "failure": True, "reason": agg_info.get("reason"),
                "payload_bits": None, "position": None,
                "n_windows": int(len(positions)),
                "best_similarity": float(similarities.max()),
                "method": method, "aggregation": agg_info}
    selected = agg_info.get("selected_indices", [])
    position = int(positions[selected[0]]) if selected else None
    payload = agg[pattern.size:pattern.size + n_payload].astype(np.int32)
    return {
        "status": "ok", "failure": False, "payload_bits": payload,
        "full_bits": agg.astype(np.int32),
        "pattern_bits": agg[:pattern.size].astype(np.int32),
        "pattern_similarity": float(pattern_similarity(agg, pattern)),
        "best_similarity": float(similarities.max()),
        "position": position, "position_seconds": (None if position is None
                                                   else position / 16000.0),
        "n_windows": int(len(positions)),
        "n_selected": int(agg_info.get("n_selected", 0)),
        "method": method, "aggregation": agg_info,
        "all_similarities": similarities,
        "all_positions": np.asarray(positions, dtype=np.int64),
        "decoded_bits_all": bits,
    }


def payload_ber(payload, reference):
    p = np.asarray(payload, dtype=np.int32).ravel()
    r = np.asarray(reference, dtype=np.int32).ravel()
    if p.size != r.size:
        return None
    return float(np.mean(p != r)) if p.size else None


def localization_error_samples(estimated_position, true_position):
    if estimated_position is None or true_position is None:
        return None
    return int(abs(int(estimated_position) - int(true_position)))
