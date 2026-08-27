#!/usr/bin/env python3
"""Deterministic Git-native candidate attestation emitted on stdout only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import unicodedata
from pathlib import Path, PurePosixPath
from typing import Any

FORMAT_VERSION = "iran-legal-git-native-attestation-v1"
HEX40 = re.compile(r"^[0-9a-f]{40}$")


def git_bytes(root: Path, *args: str, input_bytes: bytes | None = None) -> bytes:
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        input=input_bytes,
        capture_output=True,
    )
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(message or f"git command failed: {args}")
    return result.stdout


def git_text(root: Path, *args: str) -> str:
    return git_bytes(root, *args).decode("utf-8", errors="strict").strip()


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def validate_root(root: Path) -> Path:
    resolved = root.resolve(strict=True)
    if not resolved.is_dir():
        raise RuntimeError("candidate root must be a directory")
    top = Path(git_text(resolved, "rev-parse", "--show-toplevel")).resolve(strict=True)
    if top != resolved:
        raise RuntimeError("candidate root must be the Git worktree root")
    return resolved


def _decode_git_path(raw_path: bytes) -> str:
    try:
        path_text = raw_path.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise RuntimeError("non-UTF-8 Git path rejected") from exc
    rel = PurePosixPath(path_text)
    if rel.is_absolute() or ".." in rel.parts or "\\" in path_text:
        raise RuntimeError("unsafe Git path rejected")
    return path_text


def _tree_signature(root: Path, candidate: str) -> dict[str, tuple[str, str]]:
    raw = git_bytes(root, "ls-tree", "-r", "-z", "--full-tree", candidate)
    signature: dict[str, tuple[str, str]] = {}
    for item in raw.split(b"\0"):
        if not item:
            continue
        meta, raw_path = item.split(b"\t", 1)
        mode, obj_type, oid = meta.split(b" ", 2)
        if obj_type != b"blob" or mode not in {b"100644", b"100755"}:
            raise RuntimeError("non-regular Git entry rejected")
        path_text = _decode_git_path(raw_path)
        signature[path_text] = (mode.decode("ascii"), oid.decode("ascii"))
    return signature


def _index_signature(root: Path) -> dict[str, tuple[str, str]]:
    raw = git_bytes(root, "ls-files", "--stage", "-z")
    signature: dict[str, tuple[str, str]] = {}
    for item in raw.split(b"\0"):
        if not item:
            continue
        meta, raw_path = item.split(b"\t", 1)
        mode, oid, stage = meta.split(b" ", 2)
        if stage != b"0":
            raise RuntimeError("candidate index contains unmerged entries")
        path_text = _decode_git_path(raw_path)
        if path_text in signature:
            raise RuntimeError("candidate index contains duplicate entries")
        signature[path_text] = (mode.decode("ascii"), oid.decode("ascii"))
    return signature


def _assert_physical_worktree_matches_head(root: Path, tree: dict[str, tuple[str, str]]) -> None:
    for path_text, (mode, oid) in tree.items():
        physical = root.joinpath(*PurePosixPath(path_text).parts)
        if physical.is_symlink() or not physical.is_file():
            raise RuntimeError("candidate worktree must be clean")
        actual_oid = git_bytes(
            root,
            "hash-object",
            f"--path={path_text}",
            "--stdin",
            input_bytes=physical.read_bytes(),
        ).decode("ascii", errors="strict").strip()
        if actual_oid != oid:
            raise RuntimeError("candidate worktree must be clean")
        if os.name != "nt":
            expected_exec = mode == "100755"
            actual_exec = bool(physical.stat().st_mode & stat.S_IXUSR)
            if actual_exec != expected_exec:
                raise RuntimeError("candidate worktree must be clean")


def assert_exact_clean_candidate(root: Path, candidate: str) -> None:
    if not HEX40.fullmatch(candidate):
        raise RuntimeError("candidate must be lowercase 40-hex Git commit SHA")
    verified = git_text(root, "rev-parse", "--verify", f"{candidate}^{{commit}}")
    if verified != candidate or git_text(root, "rev-parse", "HEAD") != candidate:
        raise RuntimeError("candidate HEAD mismatch")
    tree = _tree_signature(root, candidate)
    if _index_signature(root) != tree:
        raise RuntimeError("candidate index must exactly match HEAD")
    _assert_physical_worktree_matches_head(root, tree)
    if git_bytes(root, "ls-files", "--others", "--exclude-standard", "-z"):
        raise RuntimeError("candidate worktree must be clean")


def _frame(digest: "hashlib._Hash", field: bytes) -> None:
    digest.update(len(field).to_bytes(8, "big"))
    digest.update(field)


def collect_entries(root: Path, candidate: str) -> list[dict[str, Any]]:
    raw = git_bytes(root, "ls-tree", "-r", "-z", "--full-tree", candidate)
    rows: list[dict[str, Any]] = []
    portable: set[str] = set()
    for item in raw.split(b"\0"):
        if not item:
            continue
        meta, raw_path = item.split(b"\t", 1)
        mode, obj_type, oid = meta.split(b" ", 2)
        if obj_type != b"blob" or mode not in {b"100644", b"100755"}:
            raise RuntimeError("non-regular Git entry rejected")
        path_text = _decode_git_path(raw_path)
        key = unicodedata.normalize("NFKC", path_text).casefold()
        if key in portable:
            raise RuntimeError("portable path collision rejected")
        portable.add(key)
        blob = git_bytes(root, "cat-file", "blob", oid.decode("ascii"))
        rows.append({
            "path": path_text,
            "mode": mode.decode("ascii"),
            "git_blob_oid": oid.decode("ascii"),
            "bytes": len(blob),
            "sha256": sha256_bytes(blob),
        })
    return sorted(rows, key=lambda row: row["path"])


def framed_tree_sha256(rows: list[dict[str, Any]]) -> str:
    digest = hashlib.sha256()
    for row in rows:
        for field in (
            row["path"].encode("utf-8"),
            row["mode"].encode("ascii"),
            row["git_blob_oid"].encode("ascii"),
            bytes.fromhex(row["sha256"]),
        ):
            _frame(digest, field)
    return digest.hexdigest()


def build_attestation(candidate_root: Path, candidate: str) -> dict[str, Any]:
    root = validate_root(candidate_root)
    assert_exact_clean_candidate(root, candidate)
    rows = collect_entries(root, candidate)
    assert_exact_clean_candidate(root, candidate)
    tree_oid = git_text(root, "rev-parse", f"{candidate}^{{tree}}")
    commit_payload = git_bytes(root, "cat-file", "commit", candidate)
    return {
        "format": FORMAT_VERSION,
        "candidate_git_commit": candidate,
        "candidate_git_tree": tree_oid,
        "candidate_commit_sha256": sha256_bytes(commit_payload),
        "candidate_tree_sha256": framed_tree_sha256(rows),
        "file_count": len(rows),
        "identity_rule": "exact Git commit/tree plus length-framed UTF-8 path, Git mode, Git blob oid, and raw blob SHA-256",
        "files": rows,
    }


def canonical_bytes(record: dict[str, Any]) -> bytes:
    return (json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-root", required=True, type=Path)
    parser.add_argument("--candidate", required=True)
    args = parser.parse_args()
    payload = canonical_bytes(build_attestation(args.candidate_root, args.candidate))
    import sys
    sys.stdout.buffer.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
