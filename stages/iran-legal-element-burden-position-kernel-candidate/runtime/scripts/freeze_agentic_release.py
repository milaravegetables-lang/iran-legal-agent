#!/usr/bin/env python3
"""Freeze a verified v0.3 source-freshness staging tree into a safe delivery.

The script is intentionally a packaging tool, not a deployment tool. It refuses
to overwrite an output, excludes private/runtime data, writes deterministic ZIPs,
and checks every generated archive before reporting a release artifact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import tempfile
import unicodedata
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, Iterable
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
VERSION = "v0.3.0-rc1"
RUNTIME_NAME = f"iran-legal-agent-runtime-{VERSION}.zip"
SOURCE_NAME = f"iran-legal-agent-runtime-source-{VERSION}.zip"
EVIDENCE_NAME = f"iran-legal-agent-runtime-development-evidence-{VERSION}.zip"
MASTER_NAME = f"iran-legal-agent-{VERSION}-MASTER-COMPLETE-DELIVERY.zip"
CHECKSUM_NAME = f"iran-legal-agent-runtime-sha256-{VERSION}.txt"
MAX_ENTRIES = 5_000
MAX_MEMBER_BYTES = 128 * 1024 * 1024
MAX_COMPRESSED_BYTES = 512 * 1024 * 1024
MAX_EXPANDED_BYTES = 1024 * 1024 * 1024
RESERVED = {"con", "prn", "aux", "nul"} | {f"{prefix}{number}" for prefix in ("com", "lpt") for number in range(1, 10)}
EXCLUDED_PARTS = {"__pycache__", ".git", "runtime-data", ".pytest_cache"}
EXCLUDED_NAMES = {".env", ".DS_Store"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".sqlite3", ".sqlite3-wal", ".sqlite3-shm"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def now_iso() -> str:
    source_date_epoch = os.getenv("SOURCE_DATE_EPOCH")
    if source_date_epoch is not None:
        try:
            epoch = int(source_date_epoch)
        except ValueError as exc:
            raise RuntimeError("SOURCE_DATE_EPOCH must be an integer UTC timestamp") from exc
        if epoch < 0:
            raise RuntimeError("SOURCE_DATE_EPOCH must be non-negative")
        return datetime.fromtimestamp(epoch, UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def safe_component(component: str) -> bool:
    folded = unicodedata.normalize("NFKC", component).casefold()
    stem = folded.split(".", 1)[0].rstrip(" .")
    return bool(component and component not in {".", ".."} and component == component.strip() and not component.endswith((".", " ")) and ":" not in component and stem not in RESERVED and not any(ord(char) < 32 or ord(char) == 127 for char in component))


def safe_archive_name(name: str) -> str:
    if not name or name.startswith("/") or "\\" in name or any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise RuntimeError(f"unsafe archive member: {name!r}")
    parts = name.split("/")
    if not all(safe_component(part) for part in parts):
        raise RuntimeError(f"unsafe archive member: {name!r}")
    return "/".join(unicodedata.normalize("NFKC", part).casefold() for part in parts)


def require_under(path: Path, root: Path) -> Path:
    resolved = path.resolve(strict=False)
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise RuntimeError("target must remain below declared staging root") from exc
    return resolved


def assert_safe_destination(path: Path, staging_root: Path, *, absent: bool) -> Path:
    target = require_under(path, staging_root)
    if target == staging_root.resolve() or target.parent.is_symlink():
        raise RuntimeError("unsafe destination root")
    if absent and (path.exists() or path.is_symlink()):
        raise RuntimeError("destination already exists")
    return target


def should_include(relative: PurePosixPath) -> bool:
    return not (set(relative.parts) & EXCLUDED_PARTS or relative.name in EXCLUDED_NAMES or relative.suffix.lower() in EXCLUDED_SUFFIXES)


def regular_files(root: Path, allowed_prefixes: tuple[str, ...] | None = None) -> list[Path]:
    paths: list[Path] = []
    for path in root.rglob("*"):
        relative = PurePosixPath(path.relative_to(root).as_posix())
        if not should_include(relative):
            continue
        if allowed_prefixes is not None and relative.parts and relative.parts[0] not in allowed_prefixes and relative.as_posix() not in allowed_prefixes:
            continue
        if path.is_symlink():
            raise RuntimeError(f"symlink rejected from package: {relative}")
        if path.is_file():
            paths.append(path)
        elif path.exists() and not path.is_dir():
            raise RuntimeError(f"unsupported filesystem entry: {relative}")
    return sorted(paths, key=lambda item: item.relative_to(root).as_posix())


def tree_manifest(root: Path, files: Iterable[Path]) -> tuple[list[dict[str, Any]], str]:
    entries: list[dict[str, Any]] = []
    digest = hashlib.sha256()
    for path in files:
        relative = path.relative_to(root).as_posix()
        member_hash = sha256_file(path)
        entry = {"path": relative, "bytes": path.stat().st_size, "sha256": member_hash}
        entries.append(entry)
        digest.update(f"{relative}\0{member_hash}\0{entry['bytes']}\n".encode("utf-8"))
    return entries, digest.hexdigest()


def deterministic_zip(destination: Path, root: Path, files: Iterable[Path]) -> None:
    if destination.exists() or destination.is_symlink():
        raise RuntimeError("ZIP target already exists")
    with ZipFile(destination, "w", compression=ZIP_DEFLATED, compresslevel=9, strict_timestamps=True) as archive:
        for path in files:
            relative = path.relative_to(root).as_posix()
            safe_archive_name(relative)
            info = ZipInfo(relative, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)


def deterministic_zip_mapping(destination: Path, mapping: dict[str, Path], texts: dict[str, str]) -> None:
    if destination.exists() or destination.is_symlink():
        raise RuntimeError("ZIP target already exists")
    names = sorted([*mapping, *texts])
    if len(names) != len(set(names)):
        raise RuntimeError("duplicate master member name")
    with ZipFile(destination, "w", compression=ZIP_DEFLATED, compresslevel=9, strict_timestamps=True) as archive:
        for name in names:
            safe_archive_name(name)
            payload = texts[name].encode("utf-8") if name in texts else mapping[name].read_bytes()
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, payload, compress_type=ZIP_DEFLATED, compresslevel=9)


def inspect_zip(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("archive must be a regular non-symlink file")
    if path.stat().st_size > MAX_COMPRESSED_BYTES:
        raise RuntimeError("archive compressed size exceeds bound")
    try:
        with ZipFile(path) as archive:
            infos = archive.infolist()
            if not 1 <= len(infos) <= MAX_ENTRIES:
                raise RuntimeError("archive entry count violates bound")
            canonical: set[str] = set()
            types: dict[str, bool] = {}
            compressed = 0
            expanded = 0
            nested = []
            for info in infos:
                if info.flag_bits & 0x1:
                    raise RuntimeError(f"encrypted member rejected: {info.filename!r}")
                mode = info.external_attr >> 16
                member_type = stat.S_IFMT(mode)
                if stat.S_ISLNK(mode) or member_type not in {0, stat.S_IFREG, stat.S_IFDIR}:
                    raise RuntimeError(f"unsupported member type: {info.filename!r}")
                is_dir = info.is_dir()
                if (is_dir and member_type == stat.S_IFREG) or (not is_dir and member_type == stat.S_IFDIR):
                    raise RuntimeError(f"file/directory mismatch: {info.filename!r}")
                raw = info.filename[:-1] if is_dir and info.filename.endswith("/") else info.filename
                normal = safe_archive_name(raw)
                if normal in canonical:
                    raise RuntimeError(f"duplicate normalized member: {info.filename!r}")
                canonical.add(normal)
                types[normal] = is_dir
                if info.file_size < 0 or info.compress_size < 0 or info.file_size > MAX_MEMBER_BYTES:
                    raise RuntimeError(f"member size bound violated: {info.filename!r}")
                compressed += info.compress_size
                expanded += info.file_size
                if compressed > MAX_COMPRESSED_BYTES or expanded > MAX_EXPANDED_BYTES:
                    raise RuntimeError("aggregate archive size bound violated")
                if info.filename.endswith(".zip"):
                    nested.append(info.filename)
            for name, is_dir in types.items():
                if not is_dir:
                    parts = name.split("/")[:-1]
                    for index in range(1, len(parts) + 1):
                        parent = "/".join(parts[:index])
                        if parent in types and not types[parent]:
                            raise RuntimeError(f"file/directory collision: {parent!r}")
            bad = archive.testzip()
            if bad:
                raise RuntimeError(f"CRC failure: {bad}")
            return {"status": "PASS", "path": path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size, "member_count": len(infos), "compressed_bytes": compressed, "expanded_bytes": expanded, "nested_zip_members": nested, "unsafe_paths": 0, "symlinks": 0, "duplicate_normalized_paths": 0}
    except BadZipFile as exc:
        raise RuntimeError("invalid ZIP") from exc


def atomic_text(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + ".tmp-" + os.urandom(6).hex())
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def evidence_status(path: Path, expected: str = "PASS") -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    actual = str(data.get("status", "")).upper()
    if actual != expected:
        raise RuntimeError(f"evidence gate failed: {path.name} status={actual!r}")
    return data


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--staging-root", required=True, type=Path)
    parser.add_argument("--evidence-dir", required=True, type=Path)
    parser.add_argument("--review", required=True, type=Path)
    args = parser.parse_args()

    staging_root = args.staging_root.resolve()
    if staging_root.is_symlink() or not staging_root.is_dir():
        raise SystemExit("staging root must be an existing non-symlink directory")
    output = assert_safe_destination(args.output_dir, staging_root, absent=True)
    evidence_dir = args.evidence_dir.resolve()
    review = args.review.resolve()
    if evidence_dir.is_symlink() or not evidence_dir.is_dir() or review.is_symlink() or not review.is_file():
        raise SystemExit("evidence directory and review must be regular staging inputs")
    baseline_static_evidence = evidence_status(evidence_dir / "agentic-static-validation.json")
    static_evidence = evidence_status(evidence_dir / "source-freshness-static-validation.json")
    test_evidence = evidence_status(evidence_dir / "test-matrix.json", expected="PASS")
    if int(test_evidence.get("totals", {}).get("fail", 1)) or int(test_evidence.get("totals", {}).get("errors", 1)):
        raise SystemExit("test evidence contains failures/errors")

    output.mkdir(mode=0o700)
    runtime_files = regular_files(ROOT, (".env.example", "README.md", "config", "docs", "migrations", "pyproject.toml", "schemas", "src", "vendor"))
    source_files = regular_files(ROOT)
    _, source_tree_hash = tree_manifest(ROOT, source_files)
    runtime_zip = output / RUNTIME_NAME
    source_zip = output / SOURCE_NAME
    deterministic_zip(runtime_zip, ROOT, runtime_files)
    deterministic_zip(source_zip, ROOT, source_files)

    # Evidence ZIP is built from independently generated evidence only; no case
    # data, credentials, or untrusted runtime data is present there.
    evidence_files = regular_files(evidence_dir)
    evidence_zip = output / EVIDENCE_NAME
    deterministic_zip(evidence_zip, evidence_dir, evidence_files)

    ledger = json.loads((ROOT / "development" / "source-freshness" / f"requirements-ledger-{VERSION}.json").read_text(encoding="utf-8"))
    for row in ledger["requirements"]:
        row["release_state"] = "released-static-deterministic"
    ledger["candidate_source_tree_sha256"] = source_tree_hash
    ledger["generated_at"] = now_iso()
    source_register = json.loads((ROOT / "development" / "source-freshness" / f"source-register-{VERSION}.json").read_text(encoding="utf-8"))
    source_register["release_candidate_source_tree_sha256"] = source_tree_hash
    source_register["generated_at"] = now_iso()
    ledger_path = output / f"iran-legal-source-freshness-requirements-ledger-{VERSION}.json"
    source_path = output / f"iran-legal-source-freshness-research-register-{VERSION}.json"
    atomic_text(ledger_path, json.dumps(ledger, ensure_ascii=False, indent=2) + "\n")
    atomic_text(source_path, json.dumps(source_register, ensure_ascii=False, indent=2) + "\n")

    specification = ROOT / "docs" / f"iran-legal-source-freshness-specification-{VERSION}.md"
    research = ROOT / "docs" / f"iran-legal-source-freshness-official-source-research-{VERSION}.md"
    threat = ROOT / "docs" / "security" / f"iran-legal-source-freshness-threat-model-{VERSION}.md"
    migration = ROOT / "docs" / f"iran-legal-agent-runtime-migration-v0.2.0-rc1-to-{VERSION}.md"
    limitations = ROOT / "docs" / f"iran-legal-agent-known-limitations-{VERSION}.md"
    adr = ROOT / "docs" / "architecture" / f"ADR-002-source-freshness-promotion-gate-{VERSION}.md"
    copies = {
        f"iran-legal-source-freshness-specification-{VERSION}.md": specification,
        f"iran-legal-source-freshness-official-source-research-{VERSION}.md": research,
        f"iran-legal-source-freshness-threat-model-{VERSION}.md": threat,
        f"iran-legal-agent-runtime-migration-v0.2.0-rc1-to-{VERSION}.md": migration,
        f"iran-legal-agent-known-limitations-{VERSION}.md": limitations,
        f"iran-legal-source-freshness-architecture-decision-{VERSION}.md": adr,
        f"iran-legal-source-freshness-independent-review-{VERSION}.md": review,
    }
    for name, source in copies.items():
        if not source.is_file():
            raise RuntimeError(f"required release source absent: {source}")
        atomic_text(output / name, source.read_text(encoding="utf-8"))

    validation_text = "\n".join(
        [
            f"# Iran Legal Agent Source Freshness Validation {VERSION}",
            "",
            "Candidate: IRAN LEGAL AGENT RUNTIME v0.3.0-rc1",
            f"Candidate source-tree hash: `{source_tree_hash}`",
            "",
            "## Executed deterministic checks",
            f"- Baseline agentic static regression: {baseline_static_evidence.get('status')} ({baseline_static_evidence.get('pass')} PASS / {baseline_static_evidence.get('fail')} FAIL).",
            f"- Source-freshness static validation: {static_evidence.get('status')} ({static_evidence.get('pass')} PASS / {static_evidence.get('fail')} FAIL).",
            f"- Test matrix: {test_evidence.get('status')} ({test_evidence.get('totals', {}).get('pass')} Pass, {test_evidence.get('totals', {}).get('fail')} Fail, {test_evidence.get('totals', {}).get('skipped')} Pending/Skipped).",
            "- Baseline RC2 and DEF-014 regressions were included in the complete matrix.",
            "- Source-freshness tests cover changed snapshots, incomplete rendering, host/document substitution, stale propagation, no automatic rewrite, and the additional Citator freshness gate.",
            "",
            "Actual-Model acceptance: Pending",
            "Human legal acceptance: Pending",
            "Official-source live acceptance: Pending",
            "ChatGPT live integration: Pending",
        ]
    ) + "\n"
    evaluation_text = "\n".join(
        [
            f"# Iran Legal Agent Source Freshness Evaluation {VERSION}",
            "",
            "## Evidence classes",
            "| Class | State | Basis |",
            "|---|---|---|",
            f"| Baseline static regression | PASS | {baseline_static_evidence.get('pass')} named existing-agentic checks |",
            f"| Source-freshness static | PASS | {static_evidence.get('pass')} named freshness checks |",
            f"| Unit | PASS | complete deterministic matrix |",
            "| Integration | PASS | existing planner/policy/executor coverage retained |",
            "| Regression | PASS | RC2, DEF-014, contracts, controlled mutations |",
            "| Adversarial | PASS | existing controls plus cross-host freshness candidate and no silent rewrite |",
            "| Actual-Model | PENDING | no configured real SDK, credential, or model ID |",
            "| Human | PENDING | no qualified Human evidence supplied |",
            "| Official-Source Live | PENDING | adapters remain disabled |",
            "| ChatGPT Live | PENDING | no target workspace connection |",
            "| Production | NOT_APPLICABLE | no production deployment authorized |",
            "",
            "The deterministic TestModelProvider is deliberately excluded from Actual-Model scoring.",
        ]
    ) + "\n"
    validation_path = output / f"iran-legal-source-freshness-validation-{VERSION}.md"
    evaluation_path = output / f"iran-legal-source-freshness-evaluation-{VERSION}.md"
    atomic_text(validation_path, validation_text)
    atomic_text(evaluation_path, evaluation_text)

    generated = [runtime_zip, source_zip, evidence_zip, ledger_path, source_path, *[output / name for name in copies], validation_path, evaluation_path]
    archive_reports = [inspect_zip(path) for path in (runtime_zip, source_zip, evidence_zip)]

    master_mapping: dict[str, Path] = {
        f"agent-runtime/{RUNTIME_NAME}": runtime_zip,
        f"agent-source/{SOURCE_NAME}": source_zip,
        f"source-freshness/{specification.name}": specification,
        f"source-research/{research.name}": research,
        f"tests/{validation_path.name}": validation_path,
        f"evaluation/{evaluation_path.name}": evaluation_path,
        f"security/{threat.name}": threat,
        f"review/{review.name}": review,
        f"migration/{migration.name}": migration,
        f"development/{EVIDENCE_NAME}": evidence_zip,
        f"specification/{specification.name}": specification,
        f"specification/{research.name}": research,
        f"requirements-and-sources/{ledger_path.name}": ledger_path,
        f"requirements-and-sources/{source_path.name}": source_path,
        f"architecture-decisions/{adr.name}": adr,
        f"known-limitations/{limitations.name}": limitations,
    }
    manifest = "\n".join(
        [
            "# Iran Legal Agent v0.3.0-rc1 Source Freshness Master Manifest",
            "",
            "Agent: IRAN LEGAL AGENT RUNTIME v0.3.0-rc1",
            "Baseline: v0.2.0-rc1 frozen source/planner-executor staging delivery",
            "Protected Core: IRAN LEGAL SYSTEM DIRECTOR v2.0.0-rc2 / 2db96ab460d14944b1f05e4c07e4290a1fe62bc36d8d559a1ef07254b1ad2053",
            f"Final source-tree/content hash: `{source_tree_hash}`",
            "",
            "Release classification: static/deterministic source-freshness staging candidate. Network fetching, embedded scheduling, automatic legal-effect promotion, and automatic conclusion rewrite are disabled.",
            "Actual-Model, qualified Human legal, Official-source live, external scheduler, ChatGPT live, and production acceptance remain Pending. No external legal/account action was performed. The bridge remains unchanged.",
        ]
    ) + "\n"
    classification = "\n".join(
        [
            "# Delivery Classification",
            "",
            f"| {RUNTIME_NAME} | RUNNABLE-RUNTIME / STAGING ONLY |",
            f"| {SOURCE_NAME} | SOURCE-CODE / DO-NOT-UPLOAD-AS-PROJECT-SOURCE |",
            f"| {EVIDENCE_NAME} | EVIDENCE-ONLY / DEVELOPMENT-ONLY |",
            "| source-freshness specification, source research, validation, evaluation, threat model, review, migration, ledger, ADR, limitations | EVIDENCE/SPECIFICATION ONLY |",
            "| ChatGPT bridge | UNCHANGED; no live bridge acceptance is included |",
            "",
            "The delivery is not approved for production, filing, court submission, live accounts, or unsupervised legal reliance.",
        ]
    ) + "\n"
    install_order = "\n".join(
        [
            "# Installation Order — staging only",
            "",
            "1. Verify the external Master SHA-256 and the internal SHA256SUMS.txt.",
            f"2. Extract `{RUNTIME_NAME}` into a new private active directory; do not co-install it with the frozen v0.2 runtime.",
            "3. Retain the exact v0.2.0-rc1 Master as rollback and use a fresh private data root for staging.",
            "4. Keep model provider `none`, all source adapters disabled, and the source-freshness policy network/scheduler/promotion flags false unless a separate authorized acceptance run exists.",
            "5. Run the shipped deterministic validation before any bridge connection or source-adapter evaluation.",
        ]
    ) + "\n"
    do_not_install = "\n".join(
        [
            "# Do Not Install / Enable",
            "",
            "Do not deploy this staging candidate to production. Do not enable court/police/account actions, source adapters, a scheduler, automatic promotion, real provider credentials, or a ChatGPT bridge connection as part of this delivery. Do not overwrite the frozen v0.2 rollback artifact or the RC2 Core.",
        ]
    ) + "\n"
    master_metadata = {
        "MANIFEST.md": manifest,
        "DELIVERY-CLASSIFICATION.md": classification,
        "INSTALLATION-ORDER.md": install_order,
        "DO-NOT-INSTALL.md": do_not_install,
    }
    member_lines = [f"{sha256_file(path)}  {name}" for name, path in sorted(master_mapping.items())]
    member_lines.extend(f"{sha256_bytes(text.encode('utf-8'))}  {name}" for name, text in sorted(master_metadata.items()))
    master_texts = {**master_metadata, "SHA256SUMS.txt": "\n".join(member_lines) + "\n"}
    master_zip = output / MASTER_NAME
    deterministic_zip_mapping(master_zip, master_mapping, master_texts)
    archive_reports.append(inspect_zip(master_zip))
    validation_record = {
        "record_type": "package-validation",
        "runtime_version": "0.3.0-rc1",
        "candidate_source_tree_sha256": source_tree_hash,
        "status": "PASS",
        "archives": archive_reports,
        "generated_at": now_iso(),
    }
    package_validation_path = output / "iran-legal-agent-runtime-package-validation-v0.3.0-rc1.json"
    atomic_text(package_validation_path, json.dumps(validation_record, ensure_ascii=False, indent=2) + "\n")

    checksum_targets = sorted([path for path in output.iterdir() if path.is_file() and path.name != CHECKSUM_NAME], key=lambda item: item.name)
    checksum_text = "\n".join(f"{sha256_file(path)}  {path.name}" for path in checksum_targets) + "\n"
    checksum_path = output / CHECKSUM_NAME
    atomic_text(checksum_path, checksum_text)
    print(json.dumps({"status": "PASS", "output": str(output), "master": MASTER_NAME, "master_sha256": sha256_file(master_zip), "source_tree_sha256": source_tree_hash, "archives": archive_reports}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
