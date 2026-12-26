"""Unified evaluation model loader for Stage 06D.

Supported checkpoints:
  * official upstream checkpoint (.pkl) via the frozen Stage 03 ``WavMarkModel``
    wrapper and its verified SHA256;
  * WavMark-CV Stage 06C formal checkpoints (.pt) containing ``model`` state,
    using the reconstructed low-level ``WavMarkNetwork`` (identical 244-key
    architecture / 2,481,712 parameters).  The wrapper validates protocol
    metadata and optional expected training step (3500 / 11500 / 69350).

All wrappers expose fp32 eval-mode encode/decode/binarize with the same
input validation and output shapes as ``WavMarkModel``.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import torch

from src.model_wrapper import (
    EXPECTED_PARAMETERS, EXPECTED_SHA256, MESSAGE_BITS, SEGMENT_SAMPLES,
    ModelError, WavMarkModel,
)
from src.training.model import build_model
from src.utils import sha256_file

STAGE_STEPS = {"stage1": 3500, "stage2": 11500, "final": 69350}
FORMAL_PROTOCOL_PREFIX = "stage06c_formal_cv"


class CheckpointEvalModel:
    def __init__(self, checkpoint_path, device="cpu", kind="custom",
                 expected_step=None, expected_sha256=None,
                 require_formal_metadata=False):
        self.checkpoint_path = Path(checkpoint_path)
        self.kind = str(kind)
        if not self.checkpoint_path.exists():
            raise ModelError("checkpoint not found: %s" % self.checkpoint_path)
        self.checkpoint_sha256 = sha256_file(self.checkpoint_path)
        if expected_sha256 and self.checkpoint_sha256 != expected_sha256:
            raise ModelError("checkpoint SHA256 mismatch: %s != %s" %
                             (self.checkpoint_sha256, expected_sha256))
        try:
            payload = torch.load(str(self.checkpoint_path), map_location="cpu",
                                 weights_only=False)
        except TypeError:
            payload = torch.load(str(self.checkpoint_path), map_location="cpu")
        if not isinstance(payload, dict) or "model" not in payload:
            raise ModelError("not a Stage 06C training checkpoint (missing 'model'): %s"
                             % self.checkpoint_path)
        extra = dict(payload.get("extra") or {})
        protocol_version = str(extra.get("protocol_version", ""))
        if require_formal_metadata and not protocol_version.startswith(FORMAL_PROTOCOL_PREFIX):
            raise ModelError("checkpoint lacks Stage 06C formal protocol metadata: %r"
                             % protocol_version)
        step = payload.get("step")
        if expected_step is not None:
            if step is None or int(step) != int(expected_step):
                raise ModelError("checkpoint step %r != expected %d" %
                                 (step, int(expected_step)))
        self.device = torch.device(device)
        self.model = build_model()
        self.model.load_state_dict(payload["model"], strict=True)
        self.model.to(self.device)
        self.model.eval()
        self.num_parameters = int(sum(p.numel() for p in self.model.parameters()))
        if self.num_parameters != EXPECTED_PARAMETERS:
            raise ModelError("unexpected parameter count: %d" % self.num_parameters)
        for p in self.model.parameters():
            p.requires_grad_(False)
        self.step = None if step is None else int(step)
        self.stage = payload.get("stage")
        self.config_hash = payload.get("config_hash")
        self.protocol_version = protocol_version
        self.extra_metadata = extra

    @staticmethod
    def _audio_array(audio):
        x = np.asarray(audio, dtype=np.float32)
        if x.ndim == 1:
            x = x[None, :]
        if x.ndim != 2 or x.shape[1] != SEGMENT_SAMPLES:
            raise ModelError("audio must have shape [B,%d], got %s" %
                             (SEGMENT_SAMPLES, x.shape))
        if not np.isfinite(x).all():
            raise ModelError("audio contains NaN/Inf")
        return x

    @staticmethod
    def _message_array(message):
        m = np.asarray(message, dtype=np.float32)
        if m.ndim == 1:
            m = m[None, :]
        if m.ndim != 2 or m.shape[1] != MESSAGE_BITS:
            raise ModelError("message must have shape [B,%d], got %s" %
                             (MESSAGE_BITS, m.shape))
        if not np.isfinite(m).all():
            raise ModelError("message contains NaN/Inf")
        return m

    def encode(self, audio, message):
        x = self._audio_array(audio)
        m = self._message_array(message)
        if x.shape[0] != m.shape[0]:
            raise ModelError("batch mismatch: audio %d vs message %d" %
                             (x.shape[0], m.shape[0]))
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
        bs = int(batch_size or 1)
        outs = []
        for i in range(0, x.shape[0], bs):
            outs.append(self.encode(x[i:i + bs], m[i:i + bs]))
        return np.concatenate(outs, axis=0)

    def batch_decode(self, audio, batch_size=None):
        x = self._audio_array(audio)
        bs = int(batch_size or 1)
        outs = []
        for i in range(0, x.shape[0], bs):
            outs.append(self.decode(x[i:i + bs]))
        return np.concatenate(outs, axis=0)

    def describe(self):
        return {
            "checkpoint_path": str(self.checkpoint_path),
            "checkpoint_sha256": self.checkpoint_sha256,
            "checkpoint_kind": self.kind,
            "protocol_version": self.protocol_version,
            "checkpoint_step": self.step,
            "checkpoint_stage_field": self.stage,
            "checkpoint_config_hash": self.config_hash,
            "parameters": self.num_parameters,
            "device": str(self.device),
            "dtype": "float32",
            "training_mode": bool(self.model.training),
            "segment_samples": SEGMENT_SAMPLES,
            "message_bits": MESSAGE_BITS,
            "binarize_rule": "decoded >= 0.5",
            "formal_metadata_present": bool(self.extra_metadata),
        }


def load_eval_model(model_kind="official", checkpoint_path=None, device="cpu",
                    expected_sha256=None, require_formal_metadata=True):
    """Instantiate official or WavMark-CV evaluation wrapper.

    model_kind:
      official : upstream checkpoint via ``WavMarkModel`` (SHA verified).
      stage1   : Stage 06C step 3500 checkpoint.
      stage2   : Stage 06C step 11500 checkpoint.
      final    : Stage 06C step 69350 checkpoint.
      custom   : explicit Stage 06C checkpoint with no step requirement.
    """
    kind = str(model_kind).lower()
    if kind == "official":
        return WavMarkModel(
            checkpoint_path=checkpoint_path,
            device=device,
            verify_sha256=True,
            expected_sha256=expected_sha256 or EXPECTED_SHA256,
            batch_size=1,
        )
    if not checkpoint_path:
        raise ModelError("--checkpoint is required for model-kind %s" % kind)
    if kind in STAGE_STEPS:
        return CheckpointEvalModel(
            checkpoint_path=checkpoint_path, device=device, kind=kind,
            expected_step=STAGE_STEPS[kind], expected_sha256=expected_sha256,
            require_formal_metadata=require_formal_metadata,
        )
    if kind == "custom":
        return CheckpointEvalModel(
            checkpoint_path=checkpoint_path, device=device, kind=kind,
            expected_step=None, expected_sha256=expected_sha256,
            require_formal_metadata=False,
        )
    raise ModelError("unknown model_kind: %r" % model_kind)
