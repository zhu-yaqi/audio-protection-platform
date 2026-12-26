"""Low-level official WavMark model wrapper for Stage 03.

Loads the verified local checkpoint with strict=True and exposes fp32,
eval-mode, no-grad encode/decode for [B, 16000] audio and [B, 32] messages.
The official binarization rule is `decoded >= 0.5`.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import torch

import wavmark

from .utils import PROJECT_ROOT, sha256_file

SEGMENT_SAMPLES = 16000
MESSAGE_BITS = 32
DEFAULT_CHECKPOINT = PROJECT_ROOT / "checkpoints" / (
    "step59000_snr39.99_pesq4.35_BERP_none0.30_mean1.81_std1.81.model.pkl"
)
EXPECTED_SHA256 = "7a3d873d115c2c644685fb4cf109bdb299718296b88c871d3cf1c8e4cbc13144"
EXPECTED_PARAMETERS = 2481712


class ModelError(RuntimeError):
    pass


class WavMarkModel:
    def __init__(self, checkpoint_path=None, device="cpu", verify_sha256=True,
                 expected_sha256=EXPECTED_SHA256, batch_size=1):
        self.checkpoint_path = Path(checkpoint_path or DEFAULT_CHECKPOINT)
        if not self.checkpoint_path.exists():
            raise ModelError("checkpoint not found: %s" % self.checkpoint_path)
        self.checkpoint_sha256 = sha256_file(self.checkpoint_path)
        if verify_sha256 and expected_sha256 and self.checkpoint_sha256 != expected_sha256:
            raise ModelError("checkpoint SHA256 mismatch: %s != %s"
                             % (self.checkpoint_sha256, expected_sha256))
        self.device = torch.device(device)
        self.batch_size = int(batch_size)
        self.model = wavmark.load_model(path=str(self.checkpoint_path))
        self.model.to(self.device)
        self.model.eval()
        self.num_parameters = int(sum(p.numel() for p in self.model.parameters()))
        if self.num_parameters != EXPECTED_PARAMETERS:
            raise ModelError("unexpected parameter count: %d" % self.num_parameters)
        for p in self.model.parameters():
            p.requires_grad_(False)

    # ---------------- input validation ----------------
    @staticmethod
    def _audio_array(audio):
        x = np.asarray(audio, dtype=np.float32)
        if x.ndim == 1:
            x = x[None, :]
        if x.ndim != 2 or x.shape[1] != SEGMENT_SAMPLES:
            raise ModelError("audio must have shape [B,%d], got %s" % (SEGMENT_SAMPLES, x.shape))
        if not np.isfinite(x).all():
            raise ModelError("audio contains NaN/Inf")
        return x

    @staticmethod
    def _message_array(message):
        m = np.asarray(message, dtype=np.float32)
        if m.ndim == 1:
            m = m[None, :]
        if m.ndim != 2 or m.shape[1] != MESSAGE_BITS:
            raise ModelError("message must have shape [B,%d], got %s" % (MESSAGE_BITS, m.shape))
        if not np.isfinite(m).all():
            raise ModelError("message contains NaN/Inf")
        return m

    # ---------------- core API ----------------
    def encode(self, audio, message):
        x = self._audio_array(audio)
        m = self._message_array(message)
        if x.shape[0] != m.shape[0]:
            raise ModelError("batch mismatch: audio %d vs message %d" % (x.shape[0], m.shape[0]))
        with torch.inference_mode():
            xt = torch.from_numpy(x).to(self.device)
            mt = torch.from_numpy(m).to(self.device)
            out = self.model.encode(xt, mt)
        out = out.detach().cpu().numpy().astype(np.float32)
        if out.shape != x.shape:
            raise ModelError("encode output shape %s != %s" % (out.shape, x.shape))
        if not np.isfinite(out).all():
            raise ModelError("encode output contains NaN/Inf")
        return out

    def decode(self, audio):
        x = self._audio_array(audio)
        with torch.inference_mode():
            xt = torch.from_numpy(x).to(self.device)
            out = self.model.decode(xt)
        out = out.detach().cpu().numpy().astype(np.float32)
        if out.shape != (x.shape[0], MESSAGE_BITS):
            raise ModelError("decode output shape %s" % (out.shape,))
        if not np.isfinite(out).all():
            raise ModelError("decode output contains NaN/Inf")
        return out

    def binarize(self, logits):
        logits = np.asarray(logits)
        return (logits >= 0.5).astype(np.int32)

    def batch_encode(self, audio, message, batch_size=None):
        x = self._audio_array(audio)
        m = self._message_array(message)
        bs = int(batch_size or self.batch_size)
        outs = []
        for i in range(0, x.shape[0], bs):
            outs.append(self.encode(x[i:i + bs], m[i:i + bs]))
        return np.concatenate(outs, axis=0)

    def batch_decode(self, audio, batch_size=None):
        x = self._audio_array(audio)
        bs = int(batch_size or self.batch_size)
        outs = []
        for i in range(0, x.shape[0], bs):
            outs.append(self.decode(x[i:i + bs]))
        return np.concatenate(outs, axis=0)

    def describe(self):
        return {
            "checkpoint_path": str(self.checkpoint_path),
            "checkpoint_sha256": self.checkpoint_sha256,
            "parameters": self.num_parameters,
            "device": str(self.device),
            "dtype": "float32",
            "training_mode": bool(self.model.training),
            "segment_samples": SEGMENT_SAMPLES,
            "message_bits": MESSAGE_BITS,
            "binarize_rule": "decoded >= 0.5",
        }
