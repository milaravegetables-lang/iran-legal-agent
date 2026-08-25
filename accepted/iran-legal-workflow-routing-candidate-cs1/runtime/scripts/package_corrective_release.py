#!/usr/bin/env python3
"""Build a byte-reproducible source ZIP for the v0.3.0-rc2 staging candidate."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_ROOT = "iran-legal-agent-runtime-v0.3.0-rc2"
EXCLUDED_PARTS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".sqlite3"}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_files() -> list[Path]:
    files: list[Path] = []
    for path in sorted(ROOT.rglob("*"), key=lambda value: value.relative_to(ROOT).as_posix()):
        relative = path.relative_to(ROOT)
        if any(part in EXCLUDED_PARTS for part in relative.parts):
            continue
        if path.is_symlink():
            raise RuntimeError(f"source tree contains a symlink: {relative.as_posix()}")
        if path.is_file():
            if path.suffix.lower() in EXCLUDED_SUFFIXES:
                raise RuntimeError(f"source tree contains a generated runtime artifact: {relative.as_posix()}")
            files.append(path)
    if not files:
        raise RuntimeError("source tree is empty")
    return files


def build(output: Path) -> dict[str, object]:
    destination = output.resolve(strict=False)
    if destination == ROOT or ROOT in destination.parents or destination.is_symlink():
        raise RuntimeError("output must be a regular path outside the source tree")
    destination.parent.mkdir(parents=True, exist_ok=True)
    files = source_files()
    manifest = [
        {
            "path": path.relative_to(ROOT).as_posix(),
            "size": path.stat().st_size,
            "sha256": file_sha256(path),
        }
        for path in files
    ]
    descriptor, raw_temporary = tempfile.mkstemp(prefix="rc2-package-", suffix=".zip", dir=destination.parent)
    os.close(descriptor)
    temporary = Path(raw_temporary)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9, strict_timestamps=True) as archive:
            for path in files:
                relative = path.relative_to(ROOT).as_posix()
                member = PurePosixPath(ARCHIVE_ROOT, relative).as_posix()
                info = zipfile.ZipInfo(member, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                info.flag_bits = 0x800
                archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return {
        "schema_version": 1,
        "record_type": "deterministic-source-package",
        "archive_root": ARCHIVE_ROOT,
        "file_count": len(manifest),
        "expanded_bytes": sum(int(item["size"]) for item in manifest),
        "zip_bytes": destination.stat().st_size,
        "zip_sha256": file_sha256(destination),
        "files": manifest,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    result = build(args.output)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.manifest:
        manifest = args.manifest.resolve(strict=False)
        if manifest == ROOT or ROOT in manifest.parents or manifest.is_symlink():
            raise RuntimeError("manifest must be a regular path outside the source tree")
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(rendered, encoding="utf-8", newline="\n")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
