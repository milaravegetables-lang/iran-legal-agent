"""Governed candidate-tree enumeration (CS1, Finding 5).

The failed candidate declared 271 files while 272 existed on disk. The cause was
an undocumented rule: the tree was enumerated *before*
`RECONCILIATION-MANIFEST.json` was written, so the declared count silently
described a different set than the one on disk, and a second build would have
folded the manifest's own changing hash back into the hash it declares.

CS1 makes the rule explicit, shared, and self-consistent. `build_manifest.py`
and the manifest tests both import from here, so the declared count and the
verified count cannot drift apart.

THE GOVERNED COUNTING RULE
--------------------------
A file is governed when it is a regular file under the candidate root and none
of the following apply:

  1. any path component is a build/tool cache: ``__pycache__``, ``.pytest_cache``
  2. any path component is a runtime data root: ``private-data``
  3. the suffix is a compiled or database artifact: ``.pyc``, ``.pyo``,
     ``.sqlite3``, ``.sqlite3-journal``
  4. the file is the manifest itself, ``RECONCILIATION-MANIFEST.json``

Rule 4 is deliberate self-exclusion: the manifest declares the hash and count of
the tree it describes, so including itself would make both values depend on
their own output and never converge. The manifest is therefore governed *by*
its own recorded hash, not by the tree hash it publishes.

Transient review artifacts live outside the candidate root and are never
enumerated.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

EXCLUDED_PATH_PARTS = frozenset({"__pycache__", ".pytest_cache", "private-data"})
EXCLUDED_SUFFIXES = frozenset({".pyc", ".pyo", ".sqlite3", ".sqlite3-journal"})
SELF_EXCLUDED_NAMES = frozenset({"RECONCILIATION-MANIFEST.json", "ROUTING-MANIFEST.json"})

COUNTING_RULE = {
    "description": "regular files under the candidate root, excluding caches, runtime data, compiled/database artifacts, and the manifest itself",
    "excluded_path_parts": sorted(EXCLUDED_PATH_PARTS),
    "excluded_suffixes": sorted(EXCLUDED_SUFFIXES),
    "self_excluded_names": sorted(SELF_EXCLUDED_NAMES),
    "self_exclusion_reason": "the manifest declares the hash and count of the tree it describes; including itself would never converge",
    "hash_algorithm": "sha256 over sorted '<relative-posix-path>:<file-sha256>' lines joined by newline",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_governed(path: Path) -> bool:
    if not path.is_file():
        return False
    if EXCLUDED_PATH_PARTS.intersection(path.parts):
        return False
    if path.suffix in EXCLUDED_SUFFIXES:
        return False
    return path.name not in SELF_EXCLUDED_NAMES


def governed_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*") if is_governed(path))


def tree_hash(root: Path) -> tuple[str, int]:
    """Return (sha256 over path+content of every governed file, governed count)."""
    entries = [f"{p.relative_to(root).as_posix()}:{sha256_file(p)}" for p in governed_files(root)]
    return hashlib.sha256("\n".join(entries).encode("utf-8")).hexdigest(), len(entries)
