#!/usr/bin/env python3
"""Static, fail-closed validation for the v0.3 source-freshness stage."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from iran_legal_agent.core_adapter import LEGAL_CORE_HASH, LegalCoreAdapter  # noqa: E402
from iran_legal_agent.models import RecordType  # noqa: E402
from iran_legal_agent.tools.catalog import TOOL_CATALOG  # noqa: E402


def safe_write(path: Path, content: str) -> None:
    target = path.resolve(strict=False)
    if path.is_symlink() or target.parent.is_symlink():
        raise RuntimeError("output target or parent is a symlink")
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
        if temporary.exists():
            temporary.unlink()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check(rows: list[dict[str, Any]], check_id: str, passed: bool, evidence: Any, severity: str = "P1") -> None:
    rows.append({"id": check_id, "status": "PASS" if passed else "FAIL", "severity_if_failed": severity, "evidence": evidence})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rows: list[dict[str, Any]] = []

    core = LegalCoreAdapter(ROOT / "vendor" / "legal-core" / "v2.0.0-rc2")
    identity = core.load_core()
    check(rows, "FRESH-STATIC-001-core-integrity", identity.get("LEGAL_CORE_HASH") == LEGAL_CORE_HASH, identity, "P0")

    registry = json.loads((ROOT / "config" / "source-adapter-status-registry.json").read_text(encoding="utf-8"))
    pending = registry.get("adapter_count") == 38 and registry.get("live_adapter_count") == 0 and all(item.get("SOURCE_ADAPTER_STATUS") == "Pending" for item in registry.get("adapters", []))
    check(rows, "FRESH-STATIC-002-adapters-pending", pending, {"adapter_count": registry.get("adapter_count"), "live_adapter_count": registry.get("live_adapter_count")}, "P0")

    policy = json.loads((ROOT / "config" / "source-freshness-policy-v0.3.0-rc1.json").read_text(encoding="utf-8"))
    policy_ok = (
        policy.get("schema_version") == 1
        and policy.get("runtime_network_fetch_enabled") is False
        and policy.get("embedded_scheduler_enabled") is False
        and policy.get("automatic_legal_effect_promotion") is False
        and policy.get("automatic_conclusion_rewrite") is False
        and set(policy.get("tiers", {})) == {"P0", "P1", "P2"}
        and int(policy.get("limits", {}).get("max_bound_dependents", 0)) == 512
    )
    check(rows, "FRESH-STATIC-003-policy-fail-closed", policy_ok, policy, "P0")

    interface = json.loads((ROOT / "config" / "interface-freeze-v0.3.0-rc1.json").read_text(encoding="utf-8"))
    interface_ok = (
        interface.get("runtime_tool_count") == 58
        and len(TOOL_CATALOG) == 58
        and interface.get("planner_source_refresh_exposure") == "DENIED"
        and interface.get("chatgpt_bridge", {}).get("changed") is False
        and interface.get("network_fetch_enabled") is False
        and interface.get("automatic_legal_effect_promotion") is False
    )
    check(rows, "FRESH-STATIC-004-interface-freeze", interface_ok, {"runtime_tools": len(TOOL_CATALOG), "interface": interface}, "P0")

    enum_ok = {RecordType.SOURCE_WATCH, RecordType.SOURCE_CHANGE}.issubset(set(RecordType))
    check(rows, "FRESH-STATIC-005-record-types", enum_ok, [value.value for value in RecordType])

    sources = (ROOT / "src" / "iran_legal_agent" / "sources.py").read_text(encoding="utf-8")
    source_markers = ["retrieval_metadata", "document_identity", "rendition_manifest", "UNVERIFIED_RENDER_MANIFEST", "SOURCE_ADAPTER_HOST_MISMATCH"]
    check(rows, "FRESH-STATIC-006-snapshot-contract", all(marker in sources for marker in source_markers), {"missing": [marker for marker in source_markers if marker not in sources]}, "P0")

    freshness = (ROOT / "src" / "iran_legal_agent" / "freshness.py").read_text(encoding="utf-8")
    freshness_markers = ["current_freshness_binding", "SOURCE_CHANGE", "max_bound_dependents", "automatic_legal_effect_promotion", "CHANGE_DETECTED_REVIEW_REQUIRED"]
    forbidden = [needle for needle in ("urllib.request", "requests.", "socket.", "subprocess.", "threading.Timer", "schedule.") if needle in freshness]
    check(rows, "FRESH-STATIC-007-no-network-or-promotion-loop", all(marker in freshness for marker in freshness_markers) and not forbidden, {"missing": [marker for marker in freshness_markers if marker not in freshness], "forbidden": forbidden}, "P0")

    citator = (ROOT / "src" / "iran_legal_agent" / "citator.py").read_text(encoding="utf-8")
    citator_markers = ["current_freshness_binding", "freshness_watch_id", "freshness_verified_for_current_use", "rendition_manifest"]
    check(rows, "FRESH-STATIC-008-citator-freshness-gate", all(marker in citator for marker in citator_markers), {"missing": [marker for marker in citator_markers if marker not in citator]}, "P0")

    required_docs = [
        "docs/iran-legal-source-freshness-specification-v0.3.0-rc1.md",
        "docs/iran-legal-source-freshness-official-source-research-v0.3.0-rc1.md",
        "docs/security/iran-legal-source-freshness-threat-model-v0.3.0-rc1.md",
        "docs/architecture/ADR-002-source-freshness-promotion-gate-v0.3.0-rc1.md",
        "docs/iran-legal-agent-runtime-migration-v0.2.0-rc1-to-v0.3.0-rc1.md",
        "docs/iran-legal-agent-known-limitations-v0.3.0-rc1.md",
    ]
    missing_docs = [path for path in required_docs if not (ROOT / path).is_file()]
    check(rows, "FRESH-STATIC-009-required-documents", not missing_docs, {"missing": missing_docs})

    ledger = json.loads((ROOT / "development" / "source-freshness" / "requirements-ledger-v0.3.0-rc1.json").read_text(encoding="utf-8"))
    requirements = ledger.get("requirements", [])
    ledger_ok = len(requirements) >= 14 and len({row.get("id") for row in requirements}) == len(requirements) and all(row.get("release_state") == "implemented" for row in requirements)
    check(rows, "FRESH-STATIC-010-requirements-ledger", ledger_ok, {"count": len(requirements), "ids": [row.get("id") for row in requirements]})

    source_register = json.loads((ROOT / "development" / "source-freshness" / "source-register-v0.3.0-rc1.json").read_text(encoding="utf-8"))
    register_ok = source_register.get("runtime_enablement") == "NONE" and len(source_register.get("sources", [])) >= 5 and all(item.get("status") == "RESEARCHED_NOT_RUNTIME_VERIFIED" for item in source_register.get("sources", []))
    check(rows, "FRESH-STATIC-011-research-register", register_ok, {"source_count": len(source_register.get("sources", [])), "runtime_enablement": source_register.get("runtime_enablement")})

    compile_errors: list[str] = []
    while_true: list[str] = []
    for path in sorted((ROOT / "src").rglob("*.py")):
        try:
            text = path.read_text(encoding="utf-8")
            compile(text, str(path), "exec")
            tree = ast.parse(text, filename=str(path))
            while_true.extend(
                f"{path.relative_to(ROOT)}:{node.lineno}"
                for node in ast.walk(tree)
                if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True
            )
        except (OSError, UnicodeError, SyntaxError) as exc:
            compile_errors.append(f"{path.relative_to(ROOT)}:{type(exc).__name__}")
    check(rows, "FRESH-STATIC-012-compiles-and-bounds", not compile_errors and not while_true, {"compile_errors": compile_errors, "while_true": while_true}, "P0")

    secret_hits: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() in {".zip", ".pyc", ".sqlite3", ".pdf"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        if any(needle in text for needle in ("sk-" + "proj-", "sk-" + "live-", "-----BEGIN " + "PRIVATE KEY-----")):
            secret_hits.append(path.relative_to(ROOT).as_posix())
    check(rows, "FRESH-STATIC-013-no-secrets", not secret_hits, secret_hits, "P0")

    failed = [row for row in rows if row["status"] == "FAIL"]
    output = {
        "record_type": "source-freshness-static-validation",
        "runtime_version": "0.3.0-rc1",
        "candidate_root": str(ROOT),
        "status": "PASS" if not failed else "FAIL",
        "pass": len(rows) - len(failed),
        "fail": len(failed),
        "checks": rows,
        "source_tree_marker": sha256_file(ROOT / "src" / "iran_legal_agent" / "freshness.py"),
        "environment": {"python": sys.version.split()[0], "platform": sys.platform},
    }
    rendered = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        safe_write(args.output, rendered)
    print(rendered, end="")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
