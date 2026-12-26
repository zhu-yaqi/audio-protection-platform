#!/usr/bin/env python3
"""Validate and install the course model-weights archive without overwriting mismatches."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
import tempfile
import zipfile
from pathlib import Path

ARCHIVE_NAME = "audio-protection-weights-v1.0.zip"
ARCHIVE_SHA256 = "0fabe3dc389dc020cad3711e2d7c0f005823a0a079c1dceb43992af2db920883"
ZIP_ROOT = "audio-protection-weights-v1.0"
WEIGHTS = {
    "official": {
        "member": f"{ZIP_ROOT}/official/step59000_snr39.99_pesq4.35_BERP_none0.30_mean1.81_std1.81.model.pkl",
        "target": "WavMark/checkpoints/step59000_snr39.99_pesq4.35_BERP_none0.30_mean1.81_std1.81.model.pkl",
        "size": 10019039,
        "sha256": "7a3d873d115c2c644685fb4cf109bdb299718296b88c871d3cf1c8e4cbc13144",
    },
    "wavmark_cv": {
        "member": f"{ZIP_ROOT}/wavmark_cv/wavmark_cv_step_069350.pt",
        "target": "WavMark/checkpoints/wavmark_cv_step_069350.pt",
        "size": 34912130,
        "sha256": "6619237d34f086bb6f36599b2c58559d9d79bc99e9752423f3c4e7b5513e0249",
    },
}
METADATA = {
    f"{ZIP_ROOT}/README.txt",
    f"{ZIP_ROOT}/SHA256SUMS.txt",
    f"{ZIP_ROOT}/weights_manifest.json",
}
ALLOWED = METADATA | {spec["member"] for spec in WEIGHTS.values()}


def digest_stream(stream) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    while True:
        block = stream.read(1024 * 1024)
        if not block:
            break
        size += len(block)
        h.update(block)
    return h.hexdigest(), size


def file_digest(path: Path) -> tuple[str, int]:
    with path.open("rb") as stream:
        return digest_stream(stream)


def safe_member(name: str) -> bool:
    if not name or name.startswith("/") or "\\" in name or "\x00" in name:
        return False
    parts = name.split("/")
    return all(part not in ("", ".", "..") for part in parts)


def validate_archive(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"weights archive must be a regular file: {path}")
    actual, size = file_digest(path)
    if actual != ARCHIVE_SHA256:
        raise ValueError(f"weights archive SHA256 mismatch: expected {ARCHIVE_SHA256}, found {actual}")
    if size < 40_000_000:
        raise ValueError("weights archive is unexpectedly small")
    try:
        zf = zipfile.ZipFile(path, "r")
    except zipfile.BadZipFile as exc:
        raise ValueError(f"not a valid zip archive: {exc}") from None
    with zf:
        infos = zf.infolist()
        if len(infos) > 20:
            raise ValueError("weights archive contains too many members")
        names = []
        total = 0
        for info in infos:
            name = info.filename
            if name.endswith("/") and safe_member(name[:-1]):
                continue
            if not safe_member(name):
                raise ValueError(f"unsafe archive member path: {name!r}")
            if info.is_dir() or stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError(f"unexpected link/directory member: {name}")
            if name in names:
                raise ValueError(f"duplicate archive member: {name}")
            if name not in ALLOWED:
                raise ValueError(f"unexpected archive member: {name}")
            names.append(name)
            total += info.file_size
        if set(names) != ALLOWED or total > 60_000_000:
            missing = sorted(ALLOWED - set(names))
            raise ValueError(f"archive member set mismatch; missing={missing} total={total}")
        for key, spec in WEIGHTS.items():
            info = zf.getinfo(spec["member"])
            if info.file_size != spec["size"]:
                raise ValueError(f"{key}: uncompressed size mismatch")
            with zf.open(info) as stream:
                sha, size = digest_stream(stream)
            if sha != spec["sha256"] or size != spec["size"]:
                raise ValueError(f"{key}: embedded weight SHA256/size mismatch")
        readme = zf.read(f"{ZIP_ROOT}/README.txt").decode("utf-8", errors="strict")
        if "Official WavMark" not in readme or "WavMark-CV" not in readme:
            raise ValueError("weights README content mismatch")
        manifest = json.loads(zf.read(f"{ZIP_ROOT}/weights_manifest.json").decode("utf-8"))
        listed = {item["model"]: item for item in manifest.get("files", [])}
        for key, spec in WEIGHTS.items():
            item = listed.get(key)
            if not item or item.get("size") != spec["size"] or item.get("sha256") != spec["sha256"]:
                raise ValueError(f"{key}: weights_manifest.json mismatch")
            if item.get("install_path") != spec["target"]:
                raise ValueError(f"{key}: unexpected install path in manifest")
        sums = {}
        for line in zf.read(f"{ZIP_ROOT}/SHA256SUMS.txt").decode("ascii").splitlines():
            if not line.strip():
                continue
            sha, name = line.split(None, 1)
            sums[name.strip().lstrip("*")] = sha
        for key, spec in WEIGHTS.items():
            rel = spec["member"][len(ZIP_ROOT) + 1:]
            if sums.get(rel) != spec["sha256"]:
                raise ValueError(f"{key}: SHA256SUMS.txt mismatch")


def target_path(root: Path, relative: str) -> Path:
    target = root / relative
    for component in (target, *target.parents):
        if component.is_symlink():
            raise ValueError(f"target path must not traverse symlinks: {component}")
    expected_parent = root / "WavMark" / "checkpoints"
    if target.parent.resolve() != expected_parent.resolve():
        raise ValueError("target outside WavMark/checkpoints")
    return target


def check_installed(root: Path) -> list[dict]:
    results = []
    for key, spec in WEIGHTS.items():
        target = target_path(root, spec["target"])
        if not target.exists():
            raise ValueError(f"missing {spec['target']}")
        if target.is_symlink() or not target.is_file():
            raise ValueError(f"not a regular target file: {spec['target']}")
        sha, size = file_digest(target)
        if sha != spec["sha256"] or size != spec["size"]:
            raise ValueError(f"installed weight differs from checksum: {spec['target']}")
        results.append({"model": key, "path": spec["target"], "size": size, "sha256": sha})
    return results


def install(root: Path, archive: Path) -> list[dict]:
    root = root.expanduser().resolve()
    if not (root / "WavMark").is_dir() or not (root / "deployment").is_dir():
        raise ValueError("--root must point to the audio-protection-platform repository root")
    validate_archive(archive)
    plan = []
    for key, spec in WEIGHTS.items():
        target = target_path(root, spec["target"])
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() or target.is_symlink():
            if target.is_symlink() or not target.is_file():
                raise ValueError(f"refusing non-regular target: {spec['target']}")
            sha, size = file_digest(target)
            if sha == spec["sha256"] and size == spec["size"]:
                plan.append({"model": key, "path": spec["target"], "state": "already_installed",
                             "size": size, "sha256": sha})
                continue
            raise ValueError(f"existing weight differs; refusing overwrite: {spec['target']}")
        plan.append({"model": key, "path": spec["target"], "state": "install"})
    if not any(item["state"] == "install" for item in plan):
        return plan
    staged = []
    try:
        with zipfile.ZipFile(archive) as zf:
            for key, spec in WEIGHTS.items():
                item = next(entry for entry in plan if entry["model"] == key)
                if item["state"] != "install":
                    continue
                target = root / spec["target"]
                fd, tmp_name = tempfile.mkstemp(prefix=".weights-", dir=target.parent)
                tmp = Path(tmp_name)
                h = hashlib.sha256()
                size = 0
                try:
                    with os.fdopen(fd, "wb") as out, zf.open(spec["member"]) as src:
                        while True:
                            block = src.read(1024 * 1024)
                            if not block:
                                break
                            out.write(block)
                            h.update(block)
                            size += len(block)
                        out.flush()
                        os.fsync(out.fileno())
                    os.chmod(tmp, 0o644)
                except Exception:
                    tmp.unlink(missing_ok=True)
                    raise
                if h.hexdigest() != spec["sha256"] or size != spec["size"]:
                    tmp.unlink(missing_ok=True)
                    raise ValueError(f"{key}: extracted bytes failed checksum")
                staged.append((tmp, target, key, spec))
        for tmp, target, key, spec in staged:
            if target.exists() or target.is_symlink():
                raise ValueError(f"target appeared during install: {spec['target']}")
            os.replace(tmp, target)
            item = next(entry for entry in plan if entry["model"] == key)
            item.update(state="installed", size=spec["size"], sha256=spec["sha256"])
    finally:
        for tmp, _, _, _ in staged:
            tmp.unlink(missing_ok=True)
    return plan


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--check-installed", action="store_true", help="verify installed weights only")
    args = parser.parse_args()
    root = args.root.expanduser().resolve()
    if args.check_installed:
        records = check_installed(root)
        for record in records:
            print(f"OK {record['path']} {record['size']} {record['sha256']}")
        return 0
    if args.archive is None:
        parser.error("--archive is required unless --check-installed is used")
    records = install(root, args.archive.expanduser())
    for record in records:
        if record["state"] == "install":
            continue
        if record["state"] == "already_installed":
            print(f"OK already installed: {record['path']}")
        else:
            print(f"installed: {record['path']} ({record['size']} B, SHA256 {record['sha256']})")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print(f"weight installation failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
