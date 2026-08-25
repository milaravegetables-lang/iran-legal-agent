#!/usr/bin/env python3
"""Static v0.2 planner/executor checks with safe, machine-readable evidence."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from iran_legal_agent.agentic import AGENTIC_FAILURE_CODES, AgentStepProposal, AgentToolCatalog  # noqa: E402
from iran_legal_agent.core_adapter import LEGAL_CORE_HASH, LegalCoreAdapter  # noqa: E402
from iran_legal_agent.tools.catalog import TOOL_CATALOG  # noqa: E402


EXPECTED_PROPOSAL_FIELDS = {
    "proposal_id", "run_id", "case_id", "state_version", "action_type", "tool_id", "arguments",
    "expected_purpose", "required_preconditions", "depends_on_step_ids", "completion_claim",
    "needs_user_input", "user_question", "blocker_code",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


class Checks:
    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def add(self, check_id: str, passed: bool, evidence: Any) -> None:
        self.rows.append({"id": check_id, "status": "PASS" if passed else "FAIL", "evidence": evidence})


def read_json(relative: str) -> dict[str, Any]:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    checks = Checks()

    custody = read_json("development/agentic/baseline-custody.json")
    agent = custody.get("agent_baseline", {})
    core_custody = custody.get("legal_core", {})
    checks.add(
        "custody.baseline",
        custody.get("status") == "PASS" and agent.get("computed_sha256") == agent.get("expected_sha256") == "201238e7115235ea61dc41d378f2f99976776ae0d441a7c8288c95b5832a2e34",
        {"baseline_sha256": agent.get("computed_sha256"), "member_count": agent.get("archive_member_count")},
    )
    checks.add(
        "custody.core",
        core_custody.get("core_content_hash") == LEGAL_CORE_HASH and core_custody.get("core_integrity") == "PASS",
        {"core_hash": core_custody.get("core_content_hash")},
    )

    core = LegalCoreAdapter(ROOT / "vendor" / "legal-core" / "v2.0.0-rc2")
    identity = core.load_core()
    checks.add("core.live-loader", identity.get("LEGAL_CORE_HASH") == LEGAL_CORE_HASH, identity)

    proposal_schema = read_json("schemas/agent-step-proposal.schema.json")
    schema_required = set(proposal_schema.get("required", []))
    pydantic_required = set(AgentStepProposal.model_json_schema().get("required", []))
    checks.add(
        "agentic.proposal-schema",
        proposal_schema.get("additionalProperties") is False and schema_required == EXPECTED_PROPOSAL_FIELDS and pydantic_required == EXPECTED_PROPOSAL_FIELDS,
        {"portable_required": sorted(schema_required), "model_required": sorted(pydantic_required)},
    )
    actions = proposal_schema.get("properties", {}).get("action_type", {}).get("enum", [])
    checks.add("agentic.proposal-actions", actions == ["CALL_TOOL", "ASK_USER", "COMPLETE", "BLOCK", "REPLAN"], actions)
    required_failures = {"MODEL_UNAVAILABLE", "MODEL_TIMEOUT", "MODEL_RATE_LIMIT", "MODEL_OUTPUT_INVALID", "PLANNER_OUTPUT_INVALID", "PLANNER_UNKNOWN_TOOL", "PLANNER_ARGUMENT_INVALID", "PLANNER_STATE_STALE", "PLANNER_FALSE_COMPLETION", "POLICY_DENIED", "TOOL_TIMEOUT", "TOOL_ERROR", "TOOL_RESULT_INVALID", "STATE_CHANGED_BEFORE_EXECUTION", "NO_GAIN_LOOP", "BUDGET_EXHAUSTED", "SOURCE_DISABLED", "CITATOR_BLOCKED", "NEEDS_USER"}
    checks.add("agentic.failure-codes", required_failures.issubset(AGENTIC_FAILURE_CODES), {"missing": sorted(required_failures - AGENTIC_FAILURE_CODES)})

    source_text = (ROOT / "src" / "iran_legal_agent" / "sources.py").read_text(encoding="utf-8")
    required_source_markers = ["SOURCE_ADAPTER_HOST_UNVERIFIED", "SOURCE_ADAPTER_HOST_MISMATCH", "SafeRedirectHandler(set(adapter_hosts))"]
    missing_source = [marker for marker in required_source_markers if marker not in source_text]
    checks.add("def014.source-host-binding", not missing_source, {"missing": missing_source})

    agentic_text = (ROOT / "src" / "iran_legal_agent" / "agentic.py").read_text(encoding="utf-8")
    required_classes = ["AgentPlanner", "AgentStepProposal", "AgentPolicyEngine", "AgentStepExecutor", "AgentRunController", "AgentRunBudget", "AgentRunStateView", "AgentStepResult"]
    missing_classes = [name for name in required_classes if f"class {name}" not in agentic_text]
    prohibited_agentic = [needle for needle in ("urllib.request", "requests.", "subprocess.", "os.system(", "socket.") if needle in agentic_text]
    checks.add("agentic.runtime-classes", not missing_classes and not prohibited_agentic, {"missing_classes": missing_classes, "prohibited": prohibited_agentic})
    checks.add("agentic.catalog-least-privilege", len(TOOL_CATALOG) == 58 and len(AgentToolCatalog._VALIDATION) <= 3 and "retrieve_official_source" not in AgentToolCatalog._VALIDATION, {"runtime_tool_count": len(TOOL_CATALOG), "max_visible": len(AgentToolCatalog._VALIDATION)})

    map_data = read_json("config/agentic-protection-map.json")
    expected_surfaces = {"planner input", "planner output", "policy engine", "function tool input", "function tool output", "hosted tool path", "MCP path", "specialist/agent-as-tool path", "final answer"}
    map_surfaces = {item.get("surface") for item in map_data.get("coverage", [])}
    checks.add("agentic.protection-map", map_surfaces == expected_surfaces and all(item.get("regression_id") for item in map_data.get("coverage", [])), {"surfaces": sorted(map_surfaces)})

    freeze = read_json("config/interface-freeze-v0.2.0-rc1.json")
    checks.add("agentic.interface-freeze", freeze.get("runtime_tool_count") == 58 and freeze.get("chatgpt_bridge", {}).get("changed") is False and len(freeze.get("agentic_classes", [])) == 8, freeze.get("chatgpt_bridge"))

    ledger = read_json("development/agentic/requirements-ledger.json")
    records = ledger.get("requirements", [])
    required_ledger_fields = {"req_id", "text", "classification", "applicability_condition", "authoritative_source_ids", "dependencies_blockers", "specification_anchor", "implementation_anchor", "validation_eval_ids", "expected_evidence_type", "affected_surface", "state", "release_decision"}
    ids = [row.get("req_id") for row in records]
    checks.add("governance.requirement-ledger", len(records) >= 33 and len(ids) == len(set(ids)) and all(required_ledger_fields <= set(row) for row in records), {"count": len(records), "duplicates": len(ids) - len(set(ids))})

    source_register = read_json("development/agentic/source-register.json")
    platform_sources = [item for item in source_register.get("sources", []) if str(item.get("source_id", "")).startswith("OPENAI-")]
    checks.add("governance.platform-sources", len(platform_sources) >= 4 and all(item.get("status") == "verified" and item.get("locator", "").startswith("https://developers.openai.com/") for item in platform_sources), {"platform_source_ids": [item.get("source_id") for item in platform_sources]})

    docs = [
        "docs/iran-legal-agentic-planner-executor-specification-v0.2.0-rc1.md",
        "docs/security/iran-legal-agentic-planner-executor-threat-model-v0.2.0-rc1.md",
        "docs/iran-legal-agent-runtime-migration-v0.1.0-p1fix1-to-v0.2.0-rc1.md",
        "docs/iran-legal-agent-known-limitations-v0.2.0-rc1.md",
    ]
    missing_docs = [name for name in docs if not (ROOT / name).is_file()]
    checks.add("docs.agentic-required", not missing_docs, missing_docs)

    compile_errors: list[str] = []
    unbounded: list[str] = []
    for path in sorted((ROOT / "src").rglob("*.py")):
        try:
            text = path.read_text(encoding="utf-8")
            compile(text, str(path), "exec")
            tree = ast.parse(text, filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
                    unbounded.append(f"{path.relative_to(ROOT)}:{node.lineno}")
        except (OSError, UnicodeError, SyntaxError) as exc:
            compile_errors.append(f"{path.relative_to(ROOT)}:{type(exc).__name__}")
    checks.add("runtime.compiles-and-bounds", not compile_errors and not unbounded, {"compile_errors": compile_errors, "while_true": unbounded})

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
    checks.add("runtime.no-secrets", not secret_hits, secret_hits)

    failed = [row for row in checks.rows if row["status"] == "FAIL"]
    output = {
        "record_type": "agentic-static-validation",
        "runtime_version": "0.2.0-rc1",
        "candidate_root": str(ROOT),
        "status": "PASS" if not failed else "FAIL",
        "pass": len(checks.rows) - len(failed),
        "fail": len(failed),
        "checks": checks.rows,
        "environment": {"python": sys.version.split()[0], "platform": sys.platform},
    }
    rendered = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        safe_write(args.output, rendered)
    print(rendered, end="")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
