#!/usr/bin/env python3
"""Deterministic external freeze evidence for governed repository candidates."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import subprocess
import unicodedata
from pathlib import Path, PurePosixPath
from typing import Any

FORMAT_VERSION = "iran-legal-deterministic-freeze-v1"
EXCLUDED_PARTS = frozenset({".git", "__pycache__", ".pytest_cache", "private-data", "runtime-data"})
EXCLUDED_SUFFIXES = frozenset({".pyc", ".pyo", ".sqlite3", ".sqlite3-journal", ".sqlite3-wal", ".sqlite3-shm"})
LEGACY_SELF_EXCLUDED_NAMES = frozenset({"RECONCILIATION-MANIFEST.json", "ROUTING-MANIFEST.json"})
VOLATILE_METADATA_TOKENS = frozenset({"generatedat", "createdat", "updatedat", "timestamp", "wallclock", "candidateroot", "candidatepath", "worktree", "absolutepath"})
ISO_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})$")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_bytes(root: Path, *args: str, input_bytes: bytes | None = None) -> bytes:
    result = subprocess.run(["git", "-C", str(root), *args], input=input_bytes, capture_output=True)
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git command failed: {message or args}")
    return result.stdout


def git_text(root: Path, *args: str) -> str:
    return git_bytes(root, *args).decode("utf-8", errors="strict").strip()


def assert_clean_git_candidate(root: Path, expected_head: str) -> None:
    if git_text(root, "rev-parse", "HEAD") != expected_head:
        raise RuntimeError("candidate HEAD changed or does not match candidate_id")
    status = git_bytes(root, "status", "--porcelain=v1", "--untracked-files=all")
    if status:
        raise RuntimeError("candidate worktree must be clean before and after freeze")


def _is_relative_to(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _excluded(relative: PurePosixPath) -> bool:
    return bool(EXCLUDED_PARTS.intersection(relative.parts) or relative.suffix.lower() in EXCLUDED_SUFFIXES)


def _is_link_or_reparse(path: Path) -> bool:
    if path.is_symlink():
        return True
    attrs = getattr(path.lstat(), "st_file_attributes", 0)
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def validate_candidate_root(candidate_root: Path) -> Path:
    if _is_link_or_reparse(candidate_root):
        raise RuntimeError("candidate root must not be a link/reparse point")
    root = candidate_root.resolve(strict=True)
    if not root.is_dir():
        raise RuntimeError("candidate root must be a directory")
    top = Path(git_text(root, "rev-parse", "--show-toplevel")).resolve(strict=True)
    if top != root:
        raise RuntimeError("candidate root must be the Git worktree root")
    return root


def _assert_no_reparse_ancestors(path: Path) -> None:
    current = path
    while True:
        if current.exists() and _is_link_or_reparse(current):
            raise RuntimeError(f"output path ancestor must not be a link/reparse point: {current}")
        if current.parent == current:
            return
        current = current.parent


def validate_output_path(candidate_root: Path, output: Path) -> Path:
    lexical = output.resolve(strict=False)
    if _is_relative_to(lexical, candidate_root):
        raise RuntimeError("freeze output must remain outside candidate root")
    output.parent.mkdir(parents=True, exist_ok=True)
    _assert_no_reparse_ancestors(output.parent)
    parent = output.parent.resolve(strict=True)
    resolved = parent / output.name
    if _is_relative_to(resolved, candidate_root):
        raise RuntimeError("freeze output must remain outside candidate root")
    if output.exists() and _is_link_or_reparse(output):
        raise RuntimeError("freeze output must not be a link/reparse point")
    return resolved


def governed_entries(candidate_root: Path, commit_sha: str) -> list[dict[str, Any]]:
    root = validate_candidate_root(candidate_root)
    raw = git_bytes(root, "ls-tree", "-r", "-z", "--full-tree", commit_sha)
    entries: list[dict[str, Any]] = []
    canonical_paths: set[str] = set()
    for item in raw.split(b"\0"):
        if not item:
            continue
        meta, raw_path = item.split(b"\t", 1)
        mode, obj_type, object_id = meta.split(b" ", 2)
        if obj_type != b"blob" or mode not in {b"100644", b"100755"}:
            name = raw_path.decode("utf-8", errors="replace")
            raise RuntimeError(f"non-regular Git entry rejected: {name} mode={mode.decode()}")
        try:
            path_text = raw_path.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise RuntimeError("non-UTF-8 Git path rejected") from exc
        relative = PurePosixPath(path_text)
        if relative.is_absolute() or "\\" in path_text or ".." in relative.parts:
            raise RuntimeError(f"unsafe Git path rejected: {path_text}")
        if _excluded(relative):
            continue
        canonical = unicodedata.normalize("NFKC", path_text).casefold()
        if canonical in canonical_paths:
            raise RuntimeError(f"portable path collision rejected: {path_text}")
        canonical_paths.add(canonical)
        blob = git_bytes(root, "cat-file", "blob", object_id.decode("ascii"))
        entries.append({"path": path_text, "bytes": len(blob), "sha256": sha256_bytes(blob)})
    return sorted(entries, key=lambda row: row["path"])


def tree_hash(entries: list[dict[str, Any]]) -> str:
    lines = [f"{row['path']}:{row['sha256']}" for row in entries]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


VOLATILE_METADATA_KEYS = frozenset({"generated_at", "created_at", "updated_at", "timestamp", "wall_clock", "candidate_root", "candidate_path", "worktree", "absolute_path"})


def validate_metadata(value: Any, candidate_root: Path, key: str = "metadata") -> None:
    if isinstance(value, dict):
        for child_key, child_value in value.items():
            if not isinstance(child_key, str) or not child_key.strip():
                raise RuntimeError("metadata keys must be non-empty strings")
            normalized = str(child_key).strip().lower().replace("-", "_")
            token = re.sub(r"[^a-z0-9]", "", normalized)
            if normalized in VOLATILE_METADATA_KEYS or token in VOLATILE_METADATA_TOKENS:
                raise RuntimeError(f"volatile/path metadata key rejected: {child_key}")
            validate_metadata(child_value, candidate_root, str(child_key))
        return
    if isinstance(value, list):
        for item in value:
            validate_metadata(item, candidate_root, key)
        return
    if isinstance(value, str):
        stripped = value.strip()
        if str(candidate_root) in value or candidate_root.as_posix() in value or Path(value).is_absolute():
            raise RuntimeError(f"absolute candidate/path metadata rejected at {key}")
        if ISO_DATETIME_RE.fullmatch(stripped):
            raise RuntimeError(f"wall-clock metadata value rejected at {key}")
    elif isinstance(value, float) and not math.isfinite(value):
        raise RuntimeError(f"non-finite metadata rejected at {key}")
    elif value is not None and not isinstance(value, (bool, int, float)):
        raise RuntimeError(f"non-JSON metadata rejected at {key}")


def validate_identifier(label: str, value: str) -> None:
    if not value or value != value.strip() or "/" in value or "\\" in value or Path(value).is_absolute():
        raise RuntimeError(f"invalid {label}")
    if ISO_DATETIME_RE.fullmatch(value):
        raise RuntimeError(f"volatile {label} rejected")


def canonical_record(candidate_root: Path, stage: str, candidate_id: str, metadata: dict[str, Any]) -> dict[str, Any]:
    root = validate_candidate_root(candidate_root)
    validate_identifier("stage", stage)
    validate_identifier("candidate_id", candidate_id)
    if not re.fullmatch(r"[0-9a-f]{40}", candidate_id):
        raise RuntimeError("candidate_id must be the exact lowercase 40-hex Git commit SHA")
    validate_metadata(metadata, root)
    assert_clean_git_candidate(root, candidate_id)
    entries = governed_entries(root, candidate_id)
    assert_clean_git_candidate(root, candidate_id)
    legacy_entries = [row for row in entries if PurePosixPath(row["path"]).name not in LEGACY_SELF_EXCLUDED_NAMES]
    return {
        "format": FORMAT_VERSION,
        "stage": stage,
        "candidate_id": candidate_id,
        "candidate_git_commit": candidate_id,
        "candidate_tree_sha256": tree_hash(legacy_entries),
        "governed_file_count": len(legacy_entries),
        "freeze_surface_sha256": tree_hash(entries),
        "freeze_file_count": len(entries),
        "counting_rule": {
            "excluded_path_parts": sorted(EXCLUDED_PARTS),
            "excluded_suffixes": sorted(EXCLUDED_SUFFIXES),
            "self_excluded_names": sorted(LEGACY_SELF_EXCLUDED_NAMES),
            "hash_algorithm": "sha256 over sorted <relative-posix-path>:<file-sha256> lines joined by newline",
            "algorithm_compatibility": "path:file-sha256 line construction; bytes are canonical Git blobs",
        },
        "freeze_counting_rule": {
            "excluded_path_parts": sorted(EXCLUDED_PARTS),
            "excluded_suffixes": sorted(EXCLUDED_SUFFIXES),
            "self_excluded_names": [],
            "purpose": "bind exact stable candidate bytes, including candidate-local manifests",
        },
        "metadata": metadata,
        "files": entries,
    }


def canonical_bytes(record: dict[str, Any]) -> bytes:
    return (json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def atomic_write(path: Path, payload: bytes) -> None:
    _assert_no_reparse_ancestors(path.parent)
    if path.exists() or path.is_symlink():
        raise RuntimeError(f"freeze output already exists: {path.name}")
    temporary = path.with_name(path.name + ".tmp-" + os.urandom(6).hex())
    try:
        with temporary.open("xb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        _assert_no_reparse_ancestors(path.parent)
        if path.exists() or path.is_symlink():
            raise RuntimeError(f"freeze output already exists: {path.name}")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def acquire_output_lock(target: Path) -> Path:
    lock = target.with_name(target.name + ".lock")
    _assert_no_reparse_ancestors(lock.parent)
    try:
        descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise RuntimeError("freeze output is locked by another writer") from exc
    os.close(descriptor)
    return lock


def release_output_lock(lock: Path) -> None:
    try:
        lock.unlink()
    except FileNotFoundError:
        pass


def freeze(candidate_root: Path, output: Path, stage: str, candidate_id: str, metadata: dict[str, Any]) -> tuple[str, int]:
    root = validate_candidate_root(candidate_root)
    target = validate_output_path(root, output)
    sidecar = validate_output_path(root, Path(str(output) + ".sha256"))
    lock = acquire_output_lock(target)
    try:
        if target.exists() or sidecar.exists():
            raise RuntimeError("freeze output pair already exists")
        record = canonical_record(root, stage, candidate_id, metadata)
        payload = canonical_bytes(record)
        digest = sha256_bytes(payload)
        atomic_write(target, payload)
        try:
            atomic_write(sidecar, (digest + "\n").encode("ascii"))
            assert_clean_git_candidate(root, candidate_id)
        except Exception:
            target.unlink(missing_ok=True)
            sidecar.unlink(missing_ok=True)
            raise
        return digest, record["governed_file_count"]
    finally:
        release_output_lock(lock)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--stage", required=True)
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--metadata-json", default="{}")
    args = parser.parse_args()
    metadata = json.loads(args.metadata_json)
    if not isinstance(metadata, dict):
        raise SystemExit("metadata-json must decode to an object")
    digest, count = freeze(args.candidate_root, args.output, args.stage, args.candidate_id, metadata)
    print(json.dumps({"status": "PASS", "freeze_sha256": digest, "governed_file_count": count}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
