#!/usr/bin/env python3
"""Deterministic Git-native candidate attestation emitted on stdout only."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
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


def assert_exact_clean_candidate(root: Path, candidate: str) -> None:
    if not HEX40.fullmatch(candidate):
        raise RuntimeError("candidate must be lowercase 40-hex Git commit SHA")
    verified = git_text(root, "rev-parse", "--verify", f"{candidate}^{{commit}}")
    if verified != candidate or git_text(root, "rev-parse", "HEAD") != candidate:
        raise RuntimeError("candidate HEAD mismatch")
    if git_bytes(root, "status", "--porcelain=v1", "--untracked-files=all"):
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
        try:
            path_text = raw_path.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise RuntimeError("non-UTF-8 Git path rejected") from exc
        rel = PurePosixPath(path_text)
        if rel.is_absolute() or ".." in rel.parts or "\\" in path_text:
            raise RuntimeError("unsafe Git path rejected")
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
