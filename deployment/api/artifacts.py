"""Per-request work directories and short-lived downloadable artifacts."""
from __future__ import annotations

import json
import os
import re
import shutil
import time
import uuid
from pathlib import Path

ID_RE = re.compile(r"^[0-9a-f]{32}$")
ALLOWED_ARTIFACT_FILES = {"original.wav", "watermarked.wav", "result.json"}
FILE_KEYS = {
    "original_wav": "original.wav",
    "watermarked_wav": "watermarked.wav",
    "result_json": "result.json",
}


def new_id() -> str:
    return uuid.uuid4().hex


def valid_id(value: str) -> bool:
    return isinstance(value, str) and bool(ID_RE.fullmatch(value))


def _remove_tree(path: Path) -> bool:
    if not path.exists() or path.is_symlink():
        return False
    shutil.rmtree(path, ignore_errors=True)
    return not path.exists()


class ArtifactStore:
    def __init__(self, runtime_dir: Path, artifact_ttl_seconds: float,
                 workdir_ttl_seconds: float):
        self.runtime_dir = Path(runtime_dir)
        self.artifacts_root = self.runtime_dir / "artifacts"
        self.work_root = self.runtime_dir / "work"
        self.ttl = float(artifact_ttl_seconds)
        self.work_ttl = float(workdir_ttl_seconds)
        self.ensure_dirs()

    def ensure_dirs(self) -> None:
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        for d in (self.artifacts_root, self.work_root):
            d.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.artifacts_root, 0o700)
            os.chmod(self.work_root, 0o700)
        except OSError:
            pass

    def new_workdir(self, request_id: str | None = None) -> tuple[str, Path]:
        rid = request_id if valid_id(request_id or "") else new_id()
        path = self.work_root / rid
        path.mkdir(mode=0o700, parents=False, exist_ok=False)
        (path / "tmp").mkdir(mode=0o700, exist_ok=True)
        return rid, path

    def cleanup_workdir(self, path: Path) -> None:
        try:
            root = self.work_root.resolve()
            original = Path(path)
            target = original.resolve()
            if not original.is_symlink() and target.parent == root and valid_id(target.name):
                _remove_tree(target)
        except OSError:
            pass

    def finalize(self, artifact_id: str, workdir: Path, file_map: dict[str, str],
                 public_response: dict) -> dict:
        """Move worker outputs into an immutable artifact dir, write result.json and URLs."""
        if not valid_id(artifact_id):
            raise ValueError("invalid artifact id")
        dest = self.artifacts_root / artifact_id
        dest.mkdir(mode=0o700, parents=False, exist_ok=False)
        files_out: dict[str, str | None] = {}
        for key, src_name in file_map.items():
            if src_name not in ALLOWED_ARTIFACT_FILES:
                continue
            src = Path(workdir) / src_name
            if key == "result_json":
                continue
            if src.is_file() and not src.is_symlink():
                target = dest / src_name
                shutil.move(str(src), str(target))
                files_out[key] = f"/api/artifacts/{artifact_id}/{src_name}"
            else:
                files_out[key] = None
        result_url = f"/api/artifacts/{artifact_id}/result.json"
        files_out["result_json"] = result_url
        public_response["files"] = files_out
        (dest / "result.json").write_text(
            json.dumps(public_response, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        try:
            os.utime(dest, None)
        except OSError:
            pass
        return public_response

    def resolve(self, artifact_id: str, filename: str) -> Path | None:
        if not valid_id(artifact_id) or filename not in ALLOWED_ARTIFACT_FILES:
            return None
        if filename == "watermarked.wav":
            # No special check here; serving only allows existing files.
            pass
        base = self.artifacts_root / artifact_id
        target = base / filename
        try:
            if not base.is_dir() or not target.is_file() or target.is_symlink():
                return None
            if target.resolve(strict=True).parent != base.resolve(strict=True):
                return None
            return target
        except OSError:
            return None

    def cleanup_expired(self, now: float | None = None) -> dict:
        now = time.time() if now is None else float(now)
        removed_artifacts = 0
        removed_work = 0
        for root, ttl, counter in (
            (self.artifacts_root, self.ttl, "artifact"),
            (self.work_root, self.work_ttl, "work"),
        ):
            try:
                children = list(root.iterdir())
            except OSError:
                continue
            for child in children:
                try:
                    if not child.is_dir() or child.is_symlink():
                        continue
                    age = now - child.stat().st_mtime
                    if age > ttl and _remove_tree(child):
                        if counter == "artifact":
                            removed_artifacts += 1
                        else:
                            removed_work += 1
                except OSError:
                    continue
        return {"removed_artifacts": removed_artifacts, "removed_workdirs": removed_work}
