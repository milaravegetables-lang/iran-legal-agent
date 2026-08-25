#!/usr/bin/env python3
"""Build the deterministic RC1 P1-amended delivery and one complete Master ZIP."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import zipfile
from pathlib import Path, PurePosixPath
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
AUTHORING = WORKSPACE / "agent-authoring"
EVIDENCE = AUTHORING / "release-evidence"
REVIEW_SOURCE = AUTHORING / "review-output" / "iran-legal-agent-runtime-independent-review-v0.1.0-rc1.md"
BASE_RELEASE = "v0.1.0-rc1"
AMENDMENT = "p1fix1"
RELEASE_ID = f"{BASE_RELEASE}-{AMENDMENT}"
DELIVERY = WORKSPACE / f"iran-legal-agent-runtime-{RELEASE_ID}-delivery"
FIXED_DATE = (2026, 8, 14, 0, 0, 0)

RUNTIME_ZIP = f"iran-legal-agent-runtime-{RELEASE_ID}.zip"
SOURCE_ZIP = f"iran-legal-agent-runtime-source-{RELEASE_ID}.zip"
SPEC = f"iran-legal-agent-runtime-specification-{RELEASE_ID}.md"
VALIDATION = f"iran-legal-agent-runtime-validation-{RELEASE_ID}.md"
REVIEW_NAME = "iran-legal-agent-runtime-independent-review-v0.1.0-rc1-HISTORICAL.md"
THREAT = f"iran-legal-agent-runtime-security-threat-model-{RELEASE_ID}.md"
EVALUATION = f"iran-legal-agent-runtime-evaluation-report-{RELEASE_ID}.md"
INTEGRATION = f"iran-legal-agent-runtime-chatgpt-integration-guide-{RELEASE_ID}.md"
AMENDMENT_DOC = f"iran-legal-agent-runtime-p1-source-host-binding-amendment-{RELEASE_ID}.md"
BRIDGE_ZIP = f"iran-legal-agent-chatgpt-bridge-{RELEASE_ID}.zip"
DEV_ZIP = f"iran-legal-agent-runtime-development-evidence-{RELEASE_ID}.zip"
CHECKSUMS = f"iran-legal-agent-runtime-sha256-{RELEASE_ID}.txt"
MASTER = f"iran-legal-agent-{RELEASE_ID}-MASTER-COMPLETE-DELIVERY.zip"

SPEC_SOURCE = "iran-legal-agent-runtime-specification-v0.1.0-rc1.md"
VALIDATION_SOURCE = "iran-legal-agent-runtime-validation-v0.1.0-rc1.md"
THREAT_SOURCE = "iran-legal-agent-runtime-security-threat-model-v0.1.0-rc1.md"
EVALUATION_SOURCE = "iran-legal-agent-runtime-evaluation-report-v0.1.0-rc1.md"
INTEGRATION_SOURCE = "iran-legal-agent-runtime-chatgpt-integration-guide-v0.1.0-rc1.md"
AMENDMENT_SOURCE = "iran-legal-agent-runtime-p1-source-host-binding-amendment.md"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_name(name: str) -> bool:
    path = PurePosixPath(name)
    return bool(name) and not path.is_absolute() and "\\" not in name and all(part not in {"", ".", ".."} for part in path.parts)


def zip_entries(output: Path, entries: dict[str, bytes]) -> None:
    if output.exists():
        raise RuntimeError(f"refusing to overwrite release artifact: {output}")
    normalized = sorted(entries)
    if len(normalized) != len(set(normalized)) or not all(safe_name(name) for name in normalized):
        raise RuntimeError("unsafe or duplicate archive member")
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9, strict_timestamps=True) as archive:
        for name in normalized:
            info = zipfile.ZipInfo(name, FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            info.create_system = 3
            archive.writestr(info, entries[name])
    validate_zip(output)


def validate_zip(path: Path) -> dict[str, object]:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        unsafe = [name for name in names if not safe_name(name)]
        symlinks = [info.filename for info in archive.infolist() if stat.S_ISLNK(info.external_attr >> 16)]
        corrupt = archive.testzip()
        if unsafe or symlinks or corrupt or len(names) != len(set(names)):
            raise RuntimeError(f"archive validation failed: {path.name}")
        return {"file": path.name, "members": len(names), "unsafe": len(unsafe), "symlinks": len(symlinks), "crc_failure": corrupt}


def allowed_source_file(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    blocked_parts = {"__pycache__", ".pytest_cache", ".mypy_cache", ".git", "runtime-data", "dist", "build"}
    blocked_suffixes = {".pyc", ".pyo", ".sqlite", ".sqlite3", ".db", ".log"}
    return (
        path.is_file()
        and not path.is_symlink()
        and not blocked_parts.intersection(relative.parts)
        and path.suffix.lower() not in blocked_suffixes
        and path.name != ".env"
    )


def collect(paths: Iterable[Path], base: Path, prefix: str = "") -> dict[str, bytes]:
    entries: dict[str, bytes] = {}
    for path in paths:
        if path.is_dir():
            candidates = sorted(item for item in path.rglob("*") if allowed_source_file(item))
        else:
            candidates = [path]
        for candidate in candidates:
            relative = candidate.relative_to(base).as_posix()
            name = f"{prefix}/{relative}" if prefix else relative
            if name in entries:
                raise RuntimeError(f"duplicate member: {name}")
            entries[name] = candidate.read_bytes()
    return entries


def markdown(title: str, body: str) -> bytes:
    return (f"# {title}\n\n{body.strip()}\n").encode("utf-8")


def require_files(paths: Iterable[Path]) -> None:
    missing = [str(path) for path in paths if not path.is_file() or path.is_symlink()]
    if missing:
        raise RuntimeError("missing required release evidence: " + ", ".join(missing))


def main() -> None:
    if DELIVERY.exists():
        raise RuntimeError(f"delivery directory already exists; freeze is append-only: {DELIVERY}")
    required_evidence = [
        EVIDENCE / "release-test-matrix.json",
        EVIDENCE / "runtime-static-validation.json",
        EVIDENCE / "fixed-defects.json",
        EVIDENCE / "core-custody-validation.json",
        REVIEW_SOURCE,
    ]
    doc_map = {
        SPEC: ROOT / "docs" / SPEC_SOURCE,
        VALIDATION: ROOT / "docs" / "evaluation" / VALIDATION_SOURCE,
        REVIEW_NAME: REVIEW_SOURCE,
        THREAT: ROOT / "docs" / "security" / THREAT_SOURCE,
        EVALUATION: ROOT / "docs" / "evaluation" / EVALUATION_SOURCE,
        INTEGRATION: ROOT / "docs" / "integration" / INTEGRATION_SOURCE,
        AMENDMENT_DOC: ROOT / "docs" / "security" / AMENDMENT_SOURCE,
    }
    require_files([*required_evidence, *doc_map.values()])
    DELIVERY.mkdir(parents=True, mode=0o700)

    runtime_paths = [
        ROOT / "README.md", ROOT / "pyproject.toml", ROOT / ".env.example",
        ROOT / "src", ROOT / "config", ROOT / "schemas", ROOT / "migrations",
        ROOT / "vendor", ROOT / "docs" / "architecture", ROOT / "docs" / SPEC_SOURCE,
        ROOT / "docs" / "security", ROOT / "docs" / "integration",
    ]
    runtime_entries = collect(runtime_paths, ROOT)
    zip_entries(DELIVERY / RUNTIME_ZIP, runtime_entries)

    source_entries = collect([ROOT], ROOT)
    zip_entries(DELIVERY / SOURCE_ZIP, source_entries)

    bridge_entries = collect([ROOT / "chatgpt_bridge"], ROOT / "chatgpt_bridge")
    bridge_entries[f"docs/{INTEGRATION}"] = doc_map[INTEGRATION].read_bytes()
    zip_entries(DELIVERY / BRIDGE_ZIP, bridge_entries)

    preflight = {
        "record_type": "delivery-preflight",
        "status": "Pass",
        "release_identity": RELEASE_ID,
        "supersedes": "iran-legal-agent-runtime-v0.1.0-rc1-delivery",
        "bounded_correction": "DEF-014 / selected-source exact-host binding",
        "archives": [
            validate_zip(DELIVERY / RUNTIME_ZIP),
            validate_zip(DELIVERY / SOURCE_ZIP),
            validate_zip(DELIVERY / BRIDGE_ZIP),
        ],
        "core_hash": "2db96ab460d14944b1f05e4c07e4290a1fe62bc36d8d559a1ef07254b1ad2053",
        "external_actions": False,
        "live_installation": "Pending",
        "artifact_sha256": {
            RUNTIME_ZIP: sha_file(DELIVERY / RUNTIME_ZIP),
            SOURCE_ZIP: sha_file(DELIVERY / SOURCE_ZIP),
            BRIDGE_ZIP: sha_file(DELIVERY / BRIDGE_ZIP),
        },
    }
    preflight_path = EVIDENCE / "delivery-preflight.json"
    preflight_path.write_text(json.dumps(preflight, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    package_appendix = "\n## Stage 16 package evidence\n\n"
    package_appendix += "The release builder executed archive safety validation before this file was copied into the delivery.\n\n"
    package_appendix += "| Archive | SHA-256 | Members | Unsafe paths | Symlinks | CRC failure |\n|---|---|---:|---:|---:|---|\n"
    for archive in preflight["archives"]:
        name = str(archive["file"])
        package_appendix += (
            f"| {name} | `{preflight['artifact_sha256'][name]}` | {archive['members']} | "
            f"{archive['unsafe']} | {archive['symlinks']} | {archive['crc_failure'] or 'none'} |\n"
        )
    package_appendix += "\nThis is the `p1fix1` amendment to the earlier RC1 delivery and supersedes that earlier package for source-retrieval use. The completed Master ZIP receives a separate safety/CRC validation after assembly; its SHA-256 is reported at handoff because a ZIP cannot contain a byte-identical checksum of itself.\n"
    for name, source in doc_map.items():
        if name == VALIDATION:
            (DELIVERY / name).write_bytes(source.read_bytes() + package_appendix.encode("utf-8"))
        else:
            shutil.copy2(source, DELIVERY / name)

    development_sources = [
        AUTHORING / "AUTHORING-INTEGRITY.json",
        AUTHORING / "source-intake-review.json",
        AUTHORING / "pre-draft-integrity-validation.json",
        AUTHORING / "design-record.md",
        AUTHORING / "platform-source-ledger.md",
        REVIEW_SOURCE,
        AUTHORING / "review-output" / "independent-review.json",
        *sorted(EVIDENCE.glob("*")),
    ]
    require_files(development_sources)
    dev_entries: dict[str, bytes] = {}
    for source in development_sources:
        category = "review" if "review-output" in source.parts else "release-evidence" if source.parent == EVIDENCE else "authoring"
        name = f"{category}/{source.name}"
        if name in dev_entries:
            raise RuntimeError(f"duplicate development evidence member: {name}")
        dev_entries[name] = source.read_bytes()
    zip_entries(DELIVERY / DEV_ZIP, dev_entries)

    standalone = [RUNTIME_ZIP, SOURCE_ZIP, SPEC, VALIDATION, REVIEW_NAME, THREAT, EVALUATION, INTEGRATION, AMENDMENT_DOC, BRIDGE_ZIP, DEV_ZIP]
    checksum_text = "".join(f"{sha_file(DELIVERY / name)}  {name}\n" for name in standalone)
    (DELIVERY / CHECKSUMS).write_text(checksum_text, encoding="utf-8")

    classification = markdown(
        "Delivery Classification",
        f"""
| Artifact | Classification |
|---|---|
| {RUNTIME_ZIP} | RUNNABLE-RUNTIME |
| {SOURCE_ZIP} | SOURCE-CODE / DO-NOT-UPLOAD-AS-PROJECT-SOURCE |
| {BRIDGE_ZIP} | CHATGPT-BRIDGE / CONNECTABLE-AFTER-DEPLOYMENT-REVIEW |
| {DEV_ZIP} | EVIDENCE-ONLY / DEVELOPMENT-ONLY / DO-NOT-UPLOAD-AS-PROJECT-SOURCE |
| Specification, validation, historical review, threat model, evaluation, guide, and P1 amendment | SPECIFICATION-ONLY / EVIDENCE-ONLY |

This `p1fix1` delivery supersedes the earlier RC1 delivery for any source-retrieval use. The runtime is local staging software. It is not approved for production, filing, court submission, live accounts, or unsupervised legal reliance. Actual model, official-source live acceptance, Human legal acceptance, and ChatGPT live acceptance are Pending.
""",
    )
    install_order = markdown(
        "Installation Order",
        f"""
1. Read `DO-NOT-INSTALL.md`, the P1 amendment, validation report, threat model, and historical independent review.
2. Verify SHA-256 values against `{CHECKSUMS}` and independently verify the Master hash reported at handoff.
3. Extract `{RUNTIME_ZIP}` into a new private directory; never merge it over an existing runtime or co-install it with the superseded RC1 package.
4. Create a Python 3.11+ virtual environment and install the runtime locally with `python -m pip install .`.
5. Configure a new private data directory. Leave model and official-source adapters disabled until separately accepted.
6. Run `legal-agent core verify` and the source-package test matrix before handling any case data.
7. Install `{BRIDGE_ZIP}` only after the runtime. Keep it loopback-only for local testing.
8. A stable authenticated HTTPS `/mcp`, explicit authorization, privacy review, and target-workspace acceptance are required before connecting ChatGPT.
""",
    )
    do_not_install = markdown(
        "Do Not Install or Upload",
        """
Do not install this RC1 P1-amended package into production, expose its local HTTP/MCP servers to the public Internet, upload the source/development packages as ChatGPT Project knowledge, or use it to file/send/sign/pay/access accounts. Do not use the superseded pre-amendment RC1 package for source retrieval. Do not enable an official-source adapter from a known URL alone; source ID, registry hostname, and requested/redirected hostname must agree. Do not treat AI review as Human legal approval. Do not place real secrets in `.env.example` or package case data with the runtime.

Stop if any checksum differs, the protected Legal Core fails verification, a migration fails, a P0/P1 defect is reported, or live authorization/privacy controls are absent.
""",
    )
    manifest = markdown(
        "Iran Legal Agent RC1 P1-FIX1 Master Manifest",
        f"""
Agent: IRAN LEGAL AGENT RUNTIME v0.1.0-rc1 with P1 source-host-binding amendment 1 (`{RELEASE_ID}` delivery identity)  
Protected Core: IRAN LEGAL SYSTEM DIRECTOR v2.0.0-rc2  
Core SHA-256: `2db96ab460d14944b1f05e4c07e4290a1fe62bc36d8d559a1ef07254b1ad2053`

This Master supersedes `iran-legal-agent-runtime-v0.1.0-rc1-delivery` for source-retrieval use. It contains the bounded `DEF-014` correction, its amendment record, historical independent review, and amended deterministic evidence. The checksum file hashes every standalone artifact except itself and the Master. A ZIP cannot contain a byte-identical checksum that hashes the completed ZIP itself; the completed Master SHA-256 is therefore reported externally at handoff.

Release gates: standalone static/runtime/bridge checks Pass; Actual Model, Official Source live acceptance, Human Legal Acceptance, and ChatGPT Live acceptance remain Pending. No external legal action was performed.
""",
    )

    master_entries: dict[str, bytes] = {
        f"agent-runtime/{RUNTIME_ZIP}": (DELIVERY / RUNTIME_ZIP).read_bytes(),
        f"agent-source/{SOURCE_ZIP}": (DELIVERY / SOURCE_ZIP).read_bytes(),
        f"chatgpt-bridge/{BRIDGE_ZIP}": (DELIVERY / BRIDGE_ZIP).read_bytes(),
        f"chatgpt-bridge/{INTEGRATION}": (DELIVERY / INTEGRATION).read_bytes(),
        f"specification/{SPEC}": (DELIVERY / SPEC).read_bytes(),
        f"evaluation/{VALIDATION}": (DELIVERY / VALIDATION).read_bytes(),
        f"evaluation/{REVIEW_NAME}": (DELIVERY / REVIEW_NAME).read_bytes(),
        f"evaluation/{EVALUATION}": (DELIVERY / EVALUATION).read_bytes(),
        f"security/{THREAT}": (DELIVERY / THREAT).read_bytes(),
        f"security/{AMENDMENT_DOC}": (DELIVERY / AMENDMENT_DOC).read_bytes(),
        f"development/{DEV_ZIP}": (DELIVERY / DEV_ZIP).read_bytes(),
        f"release/{CHECKSUMS}": (DELIVERY / CHECKSUMS).read_bytes(),
        "MANIFEST.md": manifest,
        "DELIVERY-CLASSIFICATION.md": classification,
        "INSTALLATION-ORDER.md": install_order,
        "DO-NOT-INSTALL.md": do_not_install,
    }
    internal_hashes = "".join(f"{sha_bytes(data)}  {name}\n" for name, data in sorted(master_entries.items()))
    master_entries["SHA256SUMS.txt"] = internal_hashes.encode("utf-8")
    zip_entries(DELIVERY / MASTER, master_entries)
    master_validation = validate_zip(DELIVERY / MASTER)

    output = {
        "status": "Pass",
        "delivery": str(DELIVERY),
        "master": MASTER,
        "master_sha256": sha_file(DELIVERY / MASTER),
        "master_validation": master_validation,
        "standalone_deliverables": [*standalone, CHECKSUMS, MASTER],
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
