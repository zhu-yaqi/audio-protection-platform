"""Long-audio watermark protocol (Stage 05 development, used by Stage 04A G).

Paper protocol (arXiv:2308.12770v3 Sec. 5.2):
  * 10-bit pattern + 22-bit payload = 32 bits
  * 1-s EUL, repeated embedding, 100 ms guard (1,600 samples at 16 kHz)
  * repeat encoding while SNR > 38 dB (paper) / >= 38 dB (official code)
  * cap 10 additional encodes (official code); paper gives no cap

The official 16-bit pattern + 16-bit payload mode is supported separately and
must not be mixed with the 10/22 paper mode.

Unpublished details are reproduction_choice and recorded in the returned info:
pattern sequence (official fix_pattern prefix), guard, repeat rule/cap, skip
threshold, tail handling.
"""

from __future__ import annotations

import numpy as np

from .metrics import snr_db

EUL_SAMPLES = 16000
GUARD_SAMPLES = 1600
CHUNK_SAMPLES = EUL_SAMPLES + GUARD_SAMPLES
TOTAL_BITS = 32

# Official wm_add_util.fix_pattern prefix (100-bit literal; only prefix is used).
FIX_PATTERN_FIRST_16 = np.array([1, 1, 1, 1, 0, 0, 1, 0, 0, 1, 1, 1, 0, 1, 1, 0],
                               dtype=np.int32)
FIX_PATTERN_FIRST_10 = FIX_PATTERN_FIRST_16[:10].copy()


def default_pattern(mode: str = "paper_10"):
    """Return the frozen pattern candidate: official fix_pattern prefix."""
    if mode in ("paper_10", "10"):
        return FIX_PATTERN_FIRST_10.copy()
    if mode in ("official_16", "16"):
        return FIX_PATTERN_FIRST_16.copy()
    raise ValueError("mode must be paper_10 or official_16")


def build_message(pattern_bits, payload_bits, pattern_len=None):
    """Concatenate pattern + payload and validate the 10+22 or 16+16 split."""
    p = np.asarray(pattern_bits, dtype=np.int32).ravel()
    q = np.asarray(payload_bits, dtype=np.int32).ravel()
    if pattern_len is None:
        pattern_len = p.size
    if p.size != pattern_len:
        raise ValueError("pattern length %d != pattern_len %d" % (p.size, pattern_len))
    if not np.isin(p, (0, 1)).all() or not np.isin(q, (0, 1)).all():
        raise ValueError("bits must be 0/1")
    msg = np.concatenate([p, q]).astype(np.int32)
    if msg.size != TOTAL_BITS:
        raise ValueError("total bits %d != %d" % (msg.size, TOTAL_BITS))
    if not ((pattern_len == 10 and q.size == 22)
            or (pattern_len == 16 and q.size == 16)):
        raise ValueError("only 10+22 or 16+16 are supported")
    return msg


def _encode(model, segment, message):
    x = np.asarray(segment, dtype=np.float32)[None, :]
    m = np.asarray(message, dtype=np.float32)[None, :]
    y = model.encode(x, m)[0]
    return np.asarray(y, dtype=np.float64)


def _segment_snr(original, watermarked):
    result = snr_db(np.asarray(original, dtype=np.float64),
                    np.asarray(watermarked, dtype=np.float64))
    return result["snr_db"], result["status"]


def embed_repeated(host, message, model, eul_samples=EUL_SAMPLES,
                   guard_samples=GUARD_SAMPLES, snr_min_db=20.0,
                   max_snr_db=38.0, repeat_rule="paper_gt", max_extra_encodes=10,
                   skip_below_min=True):
    """Embed one 32-bit message in every EUL chunk with a guard and SNR control.

    repeat_rule:
      * "paper_gt"    : repeat while SNR > max_snr_db (paper wording)
      * "official_ge": repeat while SNR >= max_snr_db (official code wording)
    """
    host = np.asarray(host, dtype=np.float64).ravel()
    msg = np.asarray(message, dtype=np.int32).ravel()
    if msg.size != TOTAL_BITS:
        raise ValueError("message must be 32 bits")
    if host.size < eul_samples:
        raise ValueError("host shorter than one EUL")
    chunk = int(eul_samples) + int(guard_samples)
    n_chunks = host.size // chunk
    out = host.copy()
    segments = []
    encoded = skipped = 0
    for i in range(n_chunks):
        start = i * chunk
        original = host[start:start + eul_samples]
        current = _encode(model, original, msg)
        snr, status = _segment_snr(original, current)
        rec = {"index": i, "start_sample": start,
               "start_seconds": start / 16000.0,
               "first_pass_snr_db": snr, "snr_status": status,
               "encode_calls": 1, "encoded": True, "skipped": False}
        if skip_below_min and (snr is None or snr < float(snr_min_db)):
            rec.update({"encoded": False, "skipped": True, "reason": "snr_below_min"})
            skipped += 1
            segments.append(rec)
            continue
        extra = 0
        while extra < int(max_extra_encodes):
            repeat = (snr > float(max_snr_db) if repeat_rule == "paper_gt"
                      else snr >= float(max_snr_db))
            if not repeat:
                break
            current = _encode(model, current, msg)
            snr, status = _segment_snr(original, current)
            extra += 1
        rec.update({"encode_calls": 1 + extra, "final_snr_db": snr,
                    "repeats": extra, "repeat_rule": repeat_rule})
        out[start:start + eul_samples] = current
        # guard and tail remain the original host
        encoded += 1
        segments.append(rec)
    info = {
        "host_samples": int(host.size), "output_samples": int(out.size),
        "eul_samples": int(eul_samples), "guard_samples": int(guard_samples),
        "chunk_samples": chunk, "n_chunks": int(n_chunks),
        "encoded_segments": encoded, "skipped_segments": skipped,
        "tail_samples_unwatermarked": int(host.size - n_chunks * chunk),
        "repeat_rule": repeat_rule, "max_extra_encodes": int(max_extra_encodes),
        "snr_min_db": float(snr_min_db), "max_snr_db": float(max_snr_db),
        "segments": segments,
        "paper_vs_official": {
            "repeat_rule": "paper >38 vs official >=38",
            "cap": "official 10 extra encodes; paper no cap",
            "skip": "official first-pass <20 dB skip; paper Sec.7 suggests <25 dB for silence",
        },
        "status": "ok",
    }
    return out, info


def clip_prefix(watermarked, clip_seconds, rng):
    """Paper 5.2 clip: randomly crop 0-1 s from the beginning."""
    x = np.asarray(watermarked, dtype=np.float64).ravel()
    if clip_seconds < 0 or clip_seconds > 1.0:
        raise ValueError("clip_seconds must be in [0,1]")
    n = int(round(float(clip_seconds) * 16000))
    if n >= x.size:
        raise ValueError("clip removes the whole signal")
    return x[n:].copy(), {"clip_samples": n, "clip_seconds": n / 16000.0,
                          "output_samples": int(x.size - n)}


def aggregate_candidates(candidates, similarities, method="best", threshold=None):
    """Aggregate candidate 32-bit messages.

    method:
      * "best": highest similarity; ties (within 1e-12) averaged and thresholded
      * "official_exact": only similarity == 1.0; mean of all exact matches
      * "top_k": all candidates with similarity >= threshold; mean
    """
    cand = [np.asarray(c, dtype=np.float64) for c in candidates]
    sims = np.asarray(similarities, dtype=np.float64)
    if len(cand) == 0 or sims.size != len(cand):
        return None, {"failure": True, "reason": "no_candidates"}
    if method == "official_exact":
        idx = np.flatnonzero(np.isclose(sims, 1.0, atol=1e-12))
        if idx.size == 0:
            return None, {"failure": True, "reason": "no_exact_pattern_match",
                          "best_similarity": float(sims.max())}
        rec = {"method": method, "n_selected": int(idx.size),
               "selected_indices": idx.tolist(), "failure": False}
    elif method == "best":
        best = float(sims.max())
        idx = np.flatnonzero(np.isclose(sims, best, atol=1e-12))
        rec = {"method": method, "best_similarity": best,
               "n_selected": int(idx.size), "selected_indices": idx.tolist(),
               "tie": bool(idx.size > 1), "failure": False}
    elif method == "top_k":
        if threshold is None:
            raise ValueError("top_k requires threshold")
        idx = np.flatnonzero(sims >= float(threshold))
        if idx.size == 0:
            return None, {"failure": True, "reason": "below_threshold",
                          "best_similarity": float(sims.max())}
        rec = {"method": method, "threshold": float(threshold),
               "n_selected": int(idx.size), "selected_indices": idx.tolist(),
               "failure": False}
    else:
        raise ValueError("unknown aggregation method")
    mean = np.mean(np.stack([cand[i] for i in idx], axis=0), axis=0)
    bits = (mean >= 0.5).astype(np.int32)
    rec["mean_logits_min"] = float(mean.min())
    rec["mean_logits_max"] = float(mean.max())
    return bits, rec
