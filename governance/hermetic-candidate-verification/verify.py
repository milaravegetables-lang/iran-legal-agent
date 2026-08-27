#!/usr/bin/env python3
"""Hermetic, read-only verification of an exact local Git commit snapshot."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

FORMAT_VERSION = "iran-legal-hermetic-candidate-verification-v2"
HEX40 = re.compile(r"^[0-9a-f]{40}$")
WINDOWS_INVALID = set('<>:"/\\|?*')
WINDOWS_RESERVED = {"con", "prn", "aux", "nul", "clock$"}
WINDOWS_RESERVED |= {f"com{i}" for i in range(1, 10)}
WINDOWS_RESERVED |= {f"lpt{i}" for i in range(1, 10)}
FILE_ATTRIBUTE_REPARSE_POINT = 0x400


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _is_reparse_or_link(path: Path) -> bool:
    info = os.lstat(path)
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT
    )


def _assert_no_reparse_ancestors(path: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        if os.path.lexists(current) and _is_reparse_or_link(current):
            raise RuntimeError("symlink/reparse-point path boundary rejected")
    return absolute


def _scan_no_reparse(root: Path) -> None:
    stack = [root]
    while stack:
        current = stack.pop()
        with os.scandir(current) as entries:
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode) or bool(
                    getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT
                ):
                    raise RuntimeError("symlink/reparse point inside git-dir rejected")
                if stat.S_ISDIR(info.st_mode):
                    stack.append(Path(entry.path))


def _validate_git_bin(path: Path) -> Path:
    if not path.is_absolute():
        raise RuntimeError("git-bin must be an explicit absolute path")
    absolute = _assert_no_reparse_ancestors(path)
    resolved = absolute.resolve(strict=True)
    if not resolved.is_file():
        raise RuntimeError("git-bin must identify a regular executable file")
    return resolved


def _sanitized_env(git_bin: Path) -> dict[str, str]:
    blocked = {"PATH", "PATHEXT"}
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith("GIT_") and k.upper() not in blocked
    }
    env.update(
        {
            "PATH": str(git_bin.parent),
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_PROTOCOL_FROM_USER": "0",
            "GIT_ALLOW_PROTOCOL": "",
            "LC_ALL": "C",
            "LANG": "C",
        }
    )
    return env


def _git_bytes(git_bin: Path, git_dir: Path, *args: str) -> bytes:
    command = [
        str(git_bin),
        "--no-replace-objects",
        "--no-lazy-fetch",
        "--no-optional-locks",
        f"--git-dir={git_dir}",
        *args,
    ]
    result = subprocess.run(
        command,
        input=None,
        capture_output=True,
        env=_sanitized_env(git_bin),
        check=False,
        timeout=60,
    )
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(message or f"git command failed: {args}")
    return result.stdout


def _git_text(git_bin: Path, git_dir: Path, *args: str) -> str:
    return _git_bytes(git_bin, git_dir, *args).decode("utf-8", errors="strict").strip()


def _validate_git_dir(path: Path) -> Path:
    absolute = _assert_no_reparse_ancestors(path)
    resolved = absolute.resolve(strict=True)
    if not resolved.is_dir():
        raise RuntimeError("git-dir must be a directory")
    _scan_no_reparse(resolved)
    if not (resolved / "objects").is_dir() or not (resolved / "HEAD").is_file():
        raise RuntimeError("git-dir must be a standalone Git repository directory")
    if (resolved / "commondir").exists():
        raise RuntimeError("linked-worktree git-dir rejected")
    for name in ("alternates", "http-alternates"):
        candidate = resolved / "objects" / "info" / name
        if candidate.exists():
            raise RuntimeError("external object alternates rejected")
    return resolved


def _portable_segment(segment: str) -> None:
    normalized = unicodedata.normalize("NFKC", segment)
    if normalized in {"", ".", ".."}:
        raise RuntimeError("unsafe Git path rejected")
    if normalized.endswith((" ", ".")):
        raise RuntimeError("non-portable Git path rejected")
    if any(ord(ch) < 32 or ch in WINDOWS_INVALID for ch in normalized):
        raise RuntimeError("non-portable Git path rejected")
    device_base = normalized.split(".", 1)[0].rstrip(" .").casefold()
    if device_base in WINDOWS_RESERVED:
        raise RuntimeError("Windows reserved-device Git path rejected")


def _decode_tree_name(raw_name: bytes) -> str:
    if not raw_name or b"/" in raw_name or b"\\" in raw_name:
        raise RuntimeError("unsafe Git tree entry name rejected")
    try:
        name = raw_name.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise RuntimeError("non-UTF-8 Git path rejected") from exc
    _portable_segment(name)
    return name


def _parse_commit_tree(commit_payload: bytes) -> str:
    first = commit_payload.split(b"\n", 1)[0]
    if not first.startswith(b"tree "):
        raise RuntimeError("commit object missing tree header")
    tree_oid = first[5:].decode("ascii", errors="strict")
    if not HEX40.fullmatch(tree_oid):
        raise RuntimeError("commit tree oid is not canonical SHA-1")
    return tree_oid


def _git_object_oid(obj_type: str, payload: bytes) -> str:
    if obj_type not in {"commit", "tree", "blob"}:
        raise RuntimeError("unsupported Git object type")
    header = f"{obj_type} {len(payload)}\0".encode("ascii")
    return hashlib.sha1(header + payload).hexdigest()


def _verified_object(git_bin: Path, git_dir: Path, obj_type: str, oid: str) -> bytes:
    if not HEX40.fullmatch(oid):
        raise RuntimeError("Git object oid is not canonical SHA-1")
    payload = _git_bytes(git_bin, git_dir, "cat-file", obj_type, oid)
    if _git_object_oid(obj_type, payload) != oid:
        raise RuntimeError("Git object content/type does not match requested oid")
    return payload


def _parse_tree_payload(payload: bytes) -> list[tuple[bytes, bytes, str]]:
    entries: list[tuple[bytes, bytes, str]] = []
    cursor = 0
    while cursor < len(payload):
        space = payload.find(b" ", cursor)
        if space <= cursor:
            raise RuntimeError("malformed raw Git tree entry")
        nul = payload.find(b"\0", space + 1)
        if nul <= space + 1 or nul + 21 > len(payload):
            raise RuntimeError("malformed raw Git tree entry")
        mode = payload[cursor:space]
        raw_name = payload[space + 1 : nul]
        oid = payload[nul + 1 : nul + 21].hex()
        entries.append((mode, raw_name, oid))
        cursor = nul + 21
    return entries


def _walk_tree(
    git_bin: Path,
    git_dir: Path,
    tree_oid: str,
    prefix: tuple[str, ...] = (),
    ancestors: frozenset[str] = frozenset(),
    payload: bytes | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if tree_oid in ancestors:
        raise RuntimeError("cyclic Git tree rejected")
    tree_payload = payload if payload is not None else _verified_object(
        git_bin, git_dir, "tree", tree_oid
    )
    files: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []
    sibling_keys: set[str] = set()
    next_ancestors = ancestors | {tree_oid}

    for mode, raw_name, oid in _parse_tree_payload(tree_payload):
        name = _decode_tree_name(raw_name)
        sibling_key = unicodedata.normalize("NFKC", name).casefold()
        if sibling_key in sibling_keys:
            raise RuntimeError("portable path collision rejected")
        sibling_keys.add(sibling_key)
        path_text = "/".join(prefix + (name,))

        if mode == b"40000":
            child_payload = _verified_object(git_bin, git_dir, "tree", oid)
            nodes.append(
                {
                    "kind": "tree",
                    "path": path_text,
                    "mode": "40000",
                    "git_oid": oid,
                    "object_sha256": sha256_bytes(child_payload),
                }
            )
            child_files, child_nodes = _walk_tree(
                git_bin,
                git_dir,
                oid,
                prefix + (name,),
                next_ancestors,
                child_payload,
            )
            files.extend(child_files)
            nodes.extend(child_nodes)
            continue

        if mode not in {b"100644", b"100755"}:
            raise RuntimeError("non-regular Git entry rejected")
        blob = _verified_object(git_bin, git_dir, "blob", oid)
        blob_sha256 = sha256_bytes(blob)
        files.append(
            {
                "path": path_text,
                "mode": mode.decode("ascii"),
                "git_blob_oid": oid,
                "bytes": len(blob),
                "sha256": blob_sha256,
            }
        )
        nodes.append(
            {
                "kind": "blob",
                "path": path_text,
                "mode": mode.decode("ascii"),
                "git_oid": oid,
                "object_sha256": blob_sha256,
            }
        )
    return files, nodes


def _frame(digest: Any, value: bytes) -> None:
    digest.update(len(value).to_bytes(8, "big"))
    digest.update(value)


def _framed_structure_sha256(nodes: list[dict[str, Any]]) -> str:
    digest = hashlib.sha256()
    for row in sorted(nodes, key=lambda item: (item["path"], item["kind"])):
        for value in (
            row["kind"].encode("ascii"),
            row["path"].encode("utf-8"),
            row["mode"].encode("ascii"),
            row["git_oid"].encode("ascii"),
            bytes.fromhex(row["object_sha256"]),
        ):
            _frame(digest, value)
    return digest.hexdigest()


def build_verification(git_dir: Path, candidate: str, git_bin: Path) -> dict[str, Any]:
    binary = _validate_git_bin(git_bin)
    root = _validate_git_dir(git_dir)
    if not HEX40.fullmatch(candidate):
        raise RuntimeError("candidate must be lowercase 40-hex SHA-1")
    object_format = _git_text(binary, root, "rev-parse", "--show-object-format")
    if object_format != "sha1":
        raise RuntimeError("only SHA-1 Git repositories are supported by this format")
    try:
        commit_payload = _verified_object(binary, root, "commit", candidate)
    except RuntimeError as exc:
        raise RuntimeError("candidate must identify a valid local commit object") from exc
    tree_oid = _parse_commit_tree(commit_payload)
    root_tree_payload = _verified_object(binary, root, "tree", tree_oid)
    files, nodes = _walk_tree(binary, root, tree_oid, payload=root_tree_payload)
    root_node = {
        "kind": "root-tree",
        "path": "",
        "mode": "40000",
        "git_oid": tree_oid,
        "object_sha256": sha256_bytes(root_tree_payload),
    }
    structure_sha256 = _framed_structure_sha256([root_node, *nodes])
    files = sorted(files, key=lambda row: row["path"])
    return {
        "format": FORMAT_VERSION,
        "git_object_format": object_format,
        "candidate_git_commit": candidate,
        "candidate_git_tree": tree_oid,
        "candidate_commit_sha256": sha256_bytes(commit_payload),
        "candidate_root_tree_object_sha256": sha256_bytes(root_tree_payload),
        "candidate_tree_sha256": structure_sha256,
        "candidate_structure_sha256": structure_sha256,
        "file_count": len(files),
        "directory_count": sum(1 for row in nodes if row["kind"] == "tree"),
        "identity_rule": (
            "exact raw Git commit/tree/blob snapshot; every object OID independently "
            "revalidated from raw typed object bytes; recursively framed portable paths, "
            "modes, object OIDs and SHA-256 digests"
        ),
        "files": files,
    }


def canonical_bytes(record: dict[str, Any]) -> bytes:
    text = json.dumps(
        record,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return (text + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--git-dir", required=True, type=Path)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--git-bin", required=True, type=Path)
    args = parser.parse_args()
    try:
        payload = canonical_bytes(
            build_verification(args.git_dir, args.candidate, args.git_bin)
        )
    except (RuntimeError, OSError, subprocess.SubprocessError, UnicodeError) as exc:
        print(f"verification failed: {exc}", file=sys.stderr)
        return 2
    sys.stdout.buffer.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
