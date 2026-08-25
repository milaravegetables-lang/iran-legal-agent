#!/usr/bin/env python3
"""One read-only review pass for the v0.3 source-freshness candidate."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import sys
from pathlib import Path, PurePosixPath
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from iran_legal_agent.core_adapter import LEGAL_CORE_HASH, LegalCoreAdapter  # noqa: E402
from iran_legal_agent.tools.catalog import TOOL_CATALOG  # noqa: E402


EXCLUDED_PARTS = {"__pycache__", ".git", "runtime-data", ".pytest_cache"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".sqlite3", ".sqlite3-wal", ".sqlite3-shm"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def candidate_tree_hash(root: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    count = 0
    for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
        relative = PurePosixPath(path.relative_to(root).as_posix())
        if set(relative.parts) & EXCLUDED_PARTS or relative.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        if path.is_symlink():
            raise RuntimeError(f"symlink in candidate: {relative}")
        if path.is_file():
            member_hash = sha256_file(path)
            digest.update(f"{relative.as_posix()}\0{member_hash}\0{path.stat().st_size}\n".encode("utf-8"))
            count += 1
    return count, digest.hexdigest()


def safe_write(path: Path, text: str) -> None:
    if path.exists() or path.is_symlink():
        raise RuntimeError("review output must be a new non-symlink file")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink():
        raise RuntimeError("review output parent is a symlink")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())


def row(check_id: str, passed: bool, evidence: Any, severity: str = "P1") -> dict[str, Any]:
    return {"id": check_id, "status": "PASS" if passed else "FAIL", "severity_if_failed": severity, "evidence": evidence}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve(strict=False)
    evidence = args.evidence.resolve()
    if evidence.is_symlink() or not evidence.is_dir():
        raise SystemExit("evidence must be an existing non-symlink directory")
    required = [
        evidence / "agentic-static-validation.json",
        evidence / "source-freshness-static-validation.json",
        evidence / "test-matrix.json",
    ]
    if any(not item.is_file() or item.is_symlink() for item in required):
        raise SystemExit("required evidence is missing")
    baseline_static, freshness_static, tests = [json.loads(item.read_text(encoding="utf-8")) for item in required]
    files, tree_hash = candidate_tree_hash(ROOT)
    rows: list[dict[str, Any]] = []

    core = LegalCoreAdapter(ROOT / "vendor" / "legal-core" / "v2.0.0-rc2")
    identity = core.load_core()
    rows.append(row("REVIEW-FRESH-001-core", identity.get("LEGAL_CORE_HASH") == LEGAL_CORE_HASH, identity, "P0"))

    registry = json.loads((ROOT / "config" / "source-adapter-status-registry.json").read_text(encoding="utf-8"))
    registry_ok = registry.get("adapter_count") == 38 and registry.get("live_adapter_count") == 0 and all(item.get("SOURCE_ADAPTER_STATUS") == "Pending" for item in registry.get("adapters", []))
    rows.append(row("REVIEW-FRESH-002-adapters-pending", registry_ok, {"count": registry.get("adapter_count"), "live": registry.get("live_adapter_count")}, "P0"))

    policy = json.loads((ROOT / "config" / "source-freshness-policy-v0.3.0-rc1.json").read_text(encoding="utf-8"))
    policy_ok = all(policy.get(key) is False for key in ("runtime_network_fetch_enabled", "embedded_scheduler_enabled", "automatic_legal_effect_promotion", "automatic_conclusion_rewrite"))
    rows.append(row("REVIEW-FRESH-003-policy", policy_ok, policy, "P0"))

    freshness = (ROOT / "src" / "iran_legal_agent" / "freshness.py").read_text(encoding="utf-8")
    forbidden = [needle for needle in ("urllib.request", "requests.", "socket.", "subprocess.", "threading.Timer", "schedule.") if needle in freshness]
    markers = ["class SourceFreshnessEngine", "current_freshness_binding", "SOURCE_CHANGE", "max_bound_dependents", "automatic_legal_effect_promotion"]
    rows.append(row("REVIEW-FRESH-004-boundary", not forbidden and all(marker in freshness for marker in markers) and "def promote" not in freshness, {"forbidden": forbidden, "missing": [marker for marker in markers if marker not in freshness]}, "P0"))

    source = (ROOT / "src" / "iran_legal_agent" / "sources.py").read_text(encoding="utf-8")
    source_markers = ["rendition_manifest", "retrieval_metadata", "document_identity", "UNVERIFIED_RENDER_MANIFEST", "SOURCE_ADAPTER_HOST_MISMATCH"]
    rows.append(row("REVIEW-FRESH-005-snapshot-rendition", all(marker in source for marker in source_markers), {"missing": [marker for marker in source_markers if marker not in source]}, "P0"))

    citator = (ROOT / "src" / "iran_legal_agent" / "citator.py").read_text(encoding="utf-8")
    citator_markers = ["current_freshness_binding", "freshness_watch_id", "freshness_verified_for_current_use"]
    rows.append(row("REVIEW-FRESH-006-citator", all(marker in citator for marker in citator_markers), {"missing": [marker for marker in citator_markers if marker not in citator]}, "P0"))

    interface = json.loads((ROOT / "config" / "interface-freeze-v0.3.0-rc1.json").read_text(encoding="utf-8"))
    interface_ok = len(TOOL_CATALOG) == 58 and interface.get("runtime_tool_count") == 58 and interface.get("planner_source_refresh_exposure") == "DENIED" and interface.get("chatgpt_bridge", {}).get("changed") is False
    rows.append(row("REVIEW-FRESH-007-least-privilege", interface_ok, {"tool_count": len(TOOL_CATALOG), "interface": interface}, "P0"))

    no_while_true: list[str] = []
    for path in (ROOT / "src").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        no_while_true.extend(
            f"{path.relative_to(ROOT)}:{node.lineno}"
            for node in ast.walk(tree)
            if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True
        )
    rows.append(row("REVIEW-FRESH-008-no-unbounded-loop", not no_while_true, {"while_true": no_while_true}, "P0"))

    docs = [
        ROOT / "docs" / "iran-legal-source-freshness-specification-v0.3.0-rc1.md",
        ROOT / "docs" / "iran-legal-source-freshness-official-source-research-v0.3.0-rc1.md",
        ROOT / "docs" / "security" / "iran-legal-source-freshness-threat-model-v0.3.0-rc1.md",
        ROOT / "docs" / "iran-legal-agent-runtime-migration-v0.2.0-rc1-to-v0.3.0-rc1.md",
        ROOT / "docs" / "iran-legal-agent-known-limitations-v0.3.0-rc1.md",
    ]
    rows.append(row("REVIEW-FRESH-009-docs", all(path.is_file() for path in docs), [str(path.relative_to(ROOT)) for path in docs if not path.is_file()]))

    static_ok = baseline_static.get("status") == "PASS" and freshness_static.get("status") == "PASS"
    totals = tests.get("totals", {})
    tests_ok = tests.get("status") == "pass" and int(totals.get("fail", 1)) == 0 and int(totals.get("errors", 1)) == 0 and int(totals.get("tests_run", 0)) >= 144
    rows.append(row("REVIEW-FRESH-010-evidence", static_ok and tests_ok, {"baseline_static": baseline_static.get("status"), "freshness_static": freshness_static.get("status"), "tests": totals}, "P1"))

    source_register = json.loads((ROOT / "development" / "source-freshness" / "source-register-v0.3.0-rc1.json").read_text(encoding="utf-8"))
    source_register_ok = source_register.get("runtime_enablement") == "NONE" and all(item.get("status") == "RESEARCHED_NOT_RUNTIME_VERIFIED" for item in source_register.get("sources", []))
    rows.append(row("REVIEW-FRESH-011-source-research-status", source_register_ok, {"runtime_enablement": source_register.get("runtime_enablement"), "source_count": len(source_register.get("sources", []))}, "P1"))

    failures = [item for item in rows if item["status"] == "FAIL"]
    blockers = [item for item in failures if item["severity_if_failed"] in {"P0", "P1"}]
    result = {
        "review_type": "independent-read-only-source-freshness",
        "candidate_root": str(ROOT),
        "candidate_file_count": files,
        "candidate_source_tree_sha256": tree_hash,
        "runtime_version": "v0.3.0-rc1",
        "status": "PASS" if not blockers else "FAIL",
        "p0_p1_open": len(blockers),
        "findings": rows,
        "limitations": ["Actual model, qualified Human legal, official-source live, ChatGPT live, external scheduler, and production acceptance were not claimed or performed."],
    }
    markdown = "\n".join(
        [
            "# Independent read-only review — IRAN LEGAL AGENT RUNTIME v0.3.0-rc1",
            "",
            f"Candidate root: `{ROOT}`",
            f"Candidate source-tree/content hash: `{tree_hash}`",
            f"Candidate file count: {files}",
            "Method: separate source/control review bound to executed baseline static, freshness static, and deterministic test evidence.",
            "",
            "| Review ID | Result | Severity if failed |",
            "|---|---|---|",
            *[f"| {item['id']} | {item['status']} | {item['severity_if_failed']} |" for item in rows],
            "",
            f"P0/P1 open: {len(blockers)}",
            f"Review result: {'PASS' if not blockers else 'FAIL'}",
            "",
            "This review does not establish Actual-Model, Human legal, Official-source live, ChatGPT live, scheduler, or production acceptance.",
        ]
    ) + "\n"
    safe_write(output, markdown)
    safe_write(output.with_suffix(".json"), json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not blockers else 1


if __name__ == "__main__":
    raise SystemExit(main())
