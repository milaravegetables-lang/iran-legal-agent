#!/usr/bin/env python3
"""Deterministic static validation for the bounded v0.3.0-rc2 candidate."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from iran_legal_agent.core_adapter import LEGAL_CORE_HASH, LegalCoreAdapter  # noqa: E402
from iran_legal_agent.tools.catalog import TOOL_CATALOG  # noqa: E402
from iran_legal_agent.version import (  # noqa: E402
    BASELINE_RUNTIME_VERSION,
    RUNTIME_PACKAGE_VERSION,
    RUNTIME_VERSION,
    SOURCE_FRESHNESS_CONTRACT_VERSION,
    TOOL_CONTRACT_BASELINE_VERSION,
)


EXPECTED_CORE_SHA256 = "2db96ab460d14944b1f05e4c07e4290a1fe62bc36d8d559a1ef07254b1ad2053"
EXPECTED_BASELINE_SOURCE_SHA256 = "01a4cdf7f6a81f5baf836c1b179329e75dee21e44e7cd312f4c124c5e89e3a16"
IGNORED_PARTS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def safe_write(path: Path, content: str) -> None:
    target = path.resolve(strict=False)
    if path.is_symlink() or target.parent.is_symlink() or ROOT == target or ROOT in target.parents:
        raise RuntimeError("validation output must be a regular path outside the candidate tree")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp-" + os.urandom(6).hex())
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def content_sha256(root: Path) -> str:
    entries: list[dict[str, str]] = []
    for path in sorted(root.rglob("*"), key=lambda value: value.relative_to(root).as_posix()):
        relative = path.relative_to(root)
        if any(part in IGNORED_PARTS for part in relative.parts):
            continue
        if path.is_symlink():
            raise RuntimeError(f"candidate contains a symlink: {relative.as_posix()}")
        if path.is_file():
            entries.append({"path": relative.as_posix(), "sha256": file_sha256(path)})
    encoded = json.dumps(entries, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def add(rows: list[dict[str, Any]], check_id: str, passed: bool, evidence: Any, severity: str = "P1") -> None:
    rows.append(
        {
            "id": check_id,
            "status": "PASS" if passed else "FAIL",
            "severity_if_failed": severity,
            "evidence": evidence,
        }
    )


def read_json(relative: str) -> Any:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rows: list[dict[str, Any]] = []

    versions = {
        "runtime": RUNTIME_VERSION,
        "package": RUNTIME_PACKAGE_VERSION,
        "baseline": BASELINE_RUNTIME_VERSION,
        "freshness_contract": SOURCE_FRESHNESS_CONTRACT_VERSION,
        "tool_contract_baseline": TOOL_CONTRACT_BASELINE_VERSION,
    }
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    version_ok = versions == {
        "runtime": "0.3.0-rc2",
        "package": "0.3.0rc2",
        "baseline": "0.3.0-rc1",
        "freshness_contract": "0.3.0-rc2",
        "tool_contract_baseline": "0.2.0-rc1",
    } and 'version = "0.3.0rc2"' in pyproject
    add(rows, "RC2-STATIC-001-version-boundaries", version_ok, versions, "P0")

    core_zip = ROOT / "vendor/legal-core/v2.0.0-rc2/iran-legal-system-director-skill-v2.0.0-rc2.zip"
    core = LegalCoreAdapter(ROOT / "vendor/legal-core/v2.0.0-rc2")
    core_identity = core.load_core()
    core_actual = file_sha256(core_zip)
    core_ok = (
        core_actual == EXPECTED_CORE_SHA256
        and LEGAL_CORE_HASH == EXPECTED_CORE_SHA256
        and core_identity.get("LEGAL_CORE_HASH") == EXPECTED_CORE_SHA256
    )
    add(rows, "RC2-STATIC-002-protected-core", core_ok, {"expected": EXPECTED_CORE_SHA256, "actual": core_actual}, "P0")

    policy = read_json("config/source-freshness-policy-v0.3.0-rc2.json")
    policy_ok = (
        policy.get("policy_id") == "IRAN-LEGAL-SOURCE-FRESHNESS-v0.3.0-rc2"
        and policy.get("runtime_network_fetch_enabled") is False
        and policy.get("embedded_scheduler_enabled") is False
        and policy.get("automatic_legal_effect_promotion") is False
        and policy.get("automatic_conclusion_rewrite") is False
        and policy.get("limits") == {
            "max_bound_dependents": 512,
            "max_future_clock_skew_seconds": 300,
            "max_observed_snapshots_per_watch": 256,
        }
    )
    add(rows, "RC2-STATIC-003-fail-closed-policy", policy_ok, policy, "P0")

    interface = read_json("config/interface-freeze-v0.3.0-rc2.json")
    interface_ok = (
        interface.get("runtime_version") == "v0.3.0-rc2"
        and interface.get("baseline_runtime_version") == "v0.3.0-rc1"
        and interface.get("runtime_tool_count") == len(TOOL_CATALOG) == 58
        and interface.get("planner_source_refresh_exposure") == "DENIED"
        and interface.get("chatgpt_bridge", {}).get("changed") is False
        and interface.get("network_fetch_enabled_by_default") is False
        and interface.get("embedded_scheduler_enabled") is False
        and interface.get("automatic_legal_effect_promotion") is False
    )
    add(rows, "RC2-STATIC-004-interface-freeze", interface_ok, {"tool_count": len(TOOL_CATALOG), "interface": interface}, "P0")

    registry = read_json("config/source-adapter-status-registry.json")
    adapters = registry.get("adapters", [])
    adapters_pending = (
        registry.get("adapter_count") == 38
        and registry.get("live_adapter_count") == 0
        and len(adapters) == 38
        and all(item.get("SOURCE_ADAPTER_STATUS") == "Pending" for item in adapters)
    )
    add(rows, "RC2-STATIC-005-no-live-adapter", adapters_pending, {"adapter_count": len(adapters), "live_adapter_count": registry.get("live_adapter_count")}, "P0")

    identity_text = (ROOT / "src/iran_legal_agent/document_identity.py").read_text(encoding="utf-8")
    freshness_text = (ROOT / "src/iran_legal_agent/freshness.py").read_text(encoding="utf-8")
    repository_text = (ROOT / "src/iran_legal_agent/repository.py").read_text(encoding="utf-8")
    qualification_text = (ROOT / "src/iran_legal_agent/adapter_qualification.py").read_text(encoding="utf-8")
    migration_text = (ROOT / "migrations/002_source_watch_identity.sql").read_text(encoding="utf-8")
    source_text = (ROOT / "src/iran_legal_agent/sources.py").read_text(encoding="utf-8")

    strict_identity_markers = (
        "canonical_locator",
        "stable_document_key",
        "publication_key",
        "issue_key",
        "span_key",
        "document_identity_sha256",
    )
    add(rows, "RC2-STATIC-006-exact-document-identity", all(value in identity_text for value in strict_identity_markers), {"markers": strict_identity_markers}, "P0")

    freshness_markers = (
        "SOURCE_FRESHNESS_TIME_UNTRUSTED",
        "SOURCE_FRESHNESS_TIME_ROLLBACK",
        "observed_snapshot_ids",
        "def reconcile_expired",
        "expire_source_watches_atomic",
        "max_observed_snapshots_per_watch",
    )
    forbidden_freshness = [
        needle
        for needle in ("urllib.request", "requests.", "socket.", "subprocess.", "threading.Timer", "while True")
        if needle in freshness_text
    ]
    add(rows, "RC2-STATIC-007-time-lineage-and-bounds", all(value in freshness_text for value in freshness_markers) and not forbidden_freshness, {"missing": [value for value in freshness_markers if value not in freshness_text], "forbidden": forbidden_freshness}, "P0")

    atomic_markers = ("create_source_watch_atomic", "apply_source_observation_atomic", "expire_source_watches_atomic", "BEGIN IMMEDIATE")
    atomic_ok = all(value in repository_text for value in atomic_markers) and "CREATE UNIQUE INDEX IF NOT EXISTS idx_source_watch_identity_current" in migration_text
    add(rows, "RC2-STATIC-008-atomic-unique-watch", atomic_ok, {"markers": atomic_markers}, "P0")

    qualification_markers = (
        'QUALIFICATION_CONTRACT = "PINNED-QUALIFICATION-v1"',
        "legal_core_hash",
        "independent_review",
        "qualified_at",
        "expires_at",
    )
    qualification_ok = all(value in qualification_text for value in qualification_markers) and "runtime_verified_source_ids" not in qualification_text and "AdapterQualificationVerifier" in source_text
    add(rows, "RC2-STATIC-009-pinned-adapter-qualification", qualification_ok, {"markers": qualification_markers}, "P0")

    contracts_text = (ROOT / "src/iran_legal_agent/core_contracts.py").read_text(encoding="utf-8")
    adapter_text = (ROOT / "src/iran_legal_agent/core_adapter.py").read_text(encoding="utf-8")
    contracts_ok = (
        all(value in contracts_text for value in ("def source_snapshot_contract", "def authority_contract", "def citator_result_contract"))
        and "def validate_contract" in adapter_text
        and all(isinstance(core.get_schema(schema_id), dict) for schema_id in ("source-snapshot", "authority", "citator-result"))
    )
    add(rows, "RC2-STATIC-010-protected-contract-projections", contracts_ok, {"schemas": ["source-snapshot", "authority", "citator-result"]}, "P0")

    release_doc = (ROOT / "docs/iran-legal-agent-corrective-release-v0.3.0-rc2.md").read_text(encoding="utf-8")
    limitations_doc = (ROOT / "docs/iran-legal-agent-known-limitations-v0.3.0-rc2.md").read_text(encoding="utf-8")
    migration_doc = (ROOT / "docs/iran-legal-agent-runtime-migration-v0.3.0-rc1-to-v0.3.0-rc2.md").read_text(encoding="utf-8")
    docs_ok = (
        "Live workspace acceptance: pending" in release_doc
        and "Production gate: HOLD pending live and Human evidence" in release_doc
        and "staging corrective candidate" in limitations_doc
        and EXPECTED_BASELINE_SOURCE_SHA256 in migration_doc
    )
    add(rows, "RC2-STATIC-011-truthful-release-boundary", docs_ok, {"baseline_source_sha256": EXPECTED_BASELINE_SOURCE_SHA256}, "P0")

    regression_text = (ROOT / "tests/regression/test_rc2_corrective.py").read_text(encoding="utf-8")
    regression_markers = (
        "test_p0_ttl_expiry_atomically_stales_draft_before_current_read",
        "test_p0_future_or_caller_controlled_observation_time_is_rejected",
        "test_p0_same_host_different_document_identity_is_rejected",
        "test_p0_equal_bytes_on_another_document_cannot_borrow_freshness",
        "test_p1_observation_failure_rolls_back_bindings_watch_and_invalidation",
        "test_p1_source_authority_and_citator_emit_strict_core_contracts",
    )
    add(rows, "RC2-STATIC-012-permanent-regressions", all(value in regression_text for value in regression_markers), {"markers": regression_markers}, "P0")

    compile_errors: list[str] = []
    unbounded_loops: list[str] = []
    scan_roots = (ROOT / "src", ROOT / "chatgpt_bridge/src", ROOT / "scripts", ROOT / "tests")
    for scan_root in scan_roots:
        for path in sorted(scan_root.rglob("*.py")):
            try:
                text = path.read_text(encoding="utf-8")
                compile(text, str(path), "exec")
                tree = ast.parse(text, filename=str(path))
                for node in ast.walk(tree):
                    if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
                        unbounded_loops.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}")
            except (OSError, UnicodeError, SyntaxError) as exc:
                compile_errors.append(f"{path.relative_to(ROOT).as_posix()}:{type(exc).__name__}")
    add(rows, "RC2-STATIC-013-compiles-without-unbounded-loop", not compile_errors and not unbounded_loops, {"compile_errors": compile_errors, "while_true": unbounded_loops}, "P0")

    secret_patterns = (
        re.compile(r"sk-(?:proj|live)-[A-Za-z0-9_-]{12,}"),
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    )
    secret_hits: list[str] = []
    symlinks: list[str] = []
    generated_artifacts: list[str] = []
    for path in sorted(ROOT.rglob("*")):
        relative = path.relative_to(ROOT)
        if path.is_symlink():
            symlinks.append(relative.as_posix())
            continue
        if not path.is_file():
            continue
        if any(part in IGNORED_PARTS for part in relative.parts) or path.suffix.lower() in {".pyc", ".sqlite3"}:
            generated_artifacts.append(relative.as_posix())
            continue
        if path.suffix.lower() in {".zip", ".pdf", ".png", ".jpg", ".jpeg"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if any(pattern.search(text) for pattern in secret_patterns):
            secret_hits.append(relative.as_posix())
    add(rows, "RC2-STATIC-014-package-hygiene", not secret_hits and not symlinks and not generated_artifacts, {"secret_hits": secret_hits, "symlinks": symlinks, "generated_artifacts": generated_artifacts}, "P0")

    candidate_digest = content_sha256(ROOT)
    failed = [row for row in rows if row["status"] == "FAIL"]
    output = {
        "schema_version": "1",
        "record_type": "corrective-static-validation",
        "runtime_version": RUNTIME_VERSION,
        "candidate_root": str(ROOT),
        "candidate_sha256": candidate_digest,
        "status": "PASS" if not failed else "FAIL",
        "pass": len(rows) - len(failed),
        "fail": len(failed),
        "checks": rows,
        "environment": {"python": sys.version.split()[0], "platform": sys.platform},
    }
    rendered = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        safe_write(args.output, rendered)
    print(rendered, end="")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
