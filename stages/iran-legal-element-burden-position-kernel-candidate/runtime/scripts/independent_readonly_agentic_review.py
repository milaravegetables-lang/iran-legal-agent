#!/usr/bin/env python3
"""One read-only independent review pass for the v0.2 candidate source tree."""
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

from iran_legal_agent.agentic import AGENTIC_FAILURE_CODES, AgentStepProposal  # noqa: E402
from iran_legal_agent.core_adapter import LEGAL_CORE_HASH, LegalCoreAdapter  # noqa: E402
from iran_legal_agent.tools.catalog import TOOL_CATALOG  # noqa: E402


EXCLUDED_PARTS = {"__pycache__", ".git", "runtime-data", ".pytest_cache"}
EXCLUDED_NAMES = {".env", ".DS_Store"}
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
        if set(relative.parts) & EXCLUDED_PARTS or relative.name in EXCLUDED_NAMES or relative.suffix.lower() in EXCLUDED_SUFFIXES:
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


def review_check(check_id: str, passed: bool, evidence: Any, severity: str = "P1") -> dict[str, Any]:
    return {"id": check_id, "status": "PASS" if passed else "FAIL", "severity_if_failed": severity, "evidence": evidence}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve(strict=False)
    evidence = args.evidence.resolve()
    if evidence.is_symlink() or not evidence.is_dir():
        raise SystemExit("evidence directory must be an existing non-symlink directory")
    required_evidence = [evidence / "agentic-static-validation.json", evidence / "test-matrix.json"]
    if any(not item.is_file() or item.is_symlink() for item in required_evidence):
        raise SystemExit("required validation evidence is absent")
    static = json.loads(required_evidence[0].read_text(encoding="utf-8"))
    tests = json.loads(required_evidence[1].read_text(encoding="utf-8"))
    files, tree_hash = candidate_tree_hash(ROOT)
    rows: list[dict[str, Any]] = []

    core = LegalCoreAdapter(ROOT / "vendor" / "legal-core" / "v2.0.0-rc2")
    identity = core.load_core()
    rows.append(review_check("REVIEW-CORE-001", identity.get("LEGAL_CORE_HASH") == LEGAL_CORE_HASH, identity, "P0"))
    source = (ROOT / "src" / "iran_legal_agent" / "sources.py").read_text(encoding="utf-8")
    markers = ["SOURCE_ADAPTER_HOST_UNVERIFIED", "SOURCE_ADAPTER_HOST_MISMATCH", "SafeRedirectHandler(set(adapter_hosts))"]
    rows.append(review_check("REVIEW-DEF014-002", all(marker in source for marker in markers), {"missing": [marker for marker in markers if marker not in source]}, "P0"))

    agentic = (ROOT / "src" / "iran_legal_agent" / "agentic.py").read_text(encoding="utf-8")
    required = ["class AgentPlanner", "class AgentPolicyEngine", "class AgentStepExecutor", "class AgentRunController", "PLANNER_STATE_STALE", "STATE_CHANGED_BEFORE_EXECUTION", "PLANNER_FALSE_COMPLETION", "NoGainDetector", "AGENTIC.STEP"]
    rows.append(review_check("REVIEW-AUTHORITY-003", all(marker in agentic for marker in required), {"missing": [marker for marker in required if marker not in agentic]}, "P0"))
    disallowed = [needle for needle in ("urllib.request", "requests.", "subprocess.", "os.system(", "socket.") if needle in agentic]
    rows.append(review_check("REVIEW-LEAST-PRIVILEGE-004", len(TOOL_CATALOG) == 58 and "retrieve_official_source" not in agentic.split("_VALIDATION =", 1)[1].split("\n", 1)[0] and not disallowed, {"runtime_tools": len(TOOL_CATALOG), "disallowed": disallowed}, "P1"))

    schema = json.loads((ROOT / "schemas" / "agent-step-proposal.schema.json").read_text(encoding="utf-8"))
    model_schema = AgentStepProposal.model_json_schema()
    required_fields = {"proposal_id", "run_id", "case_id", "state_version", "action_type", "tool_id", "arguments", "expected_purpose", "required_preconditions", "depends_on_step_ids", "completion_claim", "needs_user_input", "user_question", "blocker_code"}
    rows.append(review_check("REVIEW-SCHEMA-005", schema.get("additionalProperties") is False and set(schema.get("required", [])) == required_fields and set(model_schema.get("required", [])) == required_fields, {"portable": sorted(schema.get("required", [])), "model": sorted(model_schema.get("required", []))}, "P1"))

    no_while_true: list[str] = []
    for path in (ROOT / "src").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
                no_while_true.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    rows.append(review_check("REVIEW-BOUNDS-006", not no_while_true and {"MODEL_UNAVAILABLE", "PLANNER_OUTPUT_INVALID", "POLICY_DENIED", "NO_GAIN_LOOP", "BUDGET_EXHAUSTED"}.issubset(AGENTIC_FAILURE_CODES), {"while_true": no_while_true}, "P1"))

    parsed_agentic = ast.parse(agentic, filename="agentic.py")
    trace_nodes = [node for node in ast.walk(parsed_agentic) if isinstance(node, ast.FunctionDef) and node.name == "_trace"]
    trace_source = "\n".join(ast.get_source_segment(agentic, node) or "" for node in trace_nodes)
    privacy_leaks = [token for token in ("request.task", "proposal.arguments", "OPENAI_API_KEY", "content_base64", "document_body") if token in trace_source]
    rows.append(review_check("REVIEW-TRACE-PRIVACY-007", len(trace_nodes) == 1 and not privacy_leaks, {"trace_method_count": len(trace_nodes), "trace_leak_markers": privacy_leaks}, "P1"))
    rows.append(review_check("REVIEW-BRIDGE-008", (ROOT / "config" / "interface-freeze-v0.2.0-rc1.json").is_file() and json.loads((ROOT / "config" / "interface-freeze-v0.2.0-rc1.json").read_text(encoding="utf-8"))["chatgpt_bridge"]["changed"] is False, {"bridge_changed": False}, "P1"))
    rows.append(review_check("REVIEW-EVIDENCE-009", static.get("status") == "PASS" and tests.get("status") == "pass" and int(tests.get("totals", {}).get("fail", 1)) == 0 and int(tests.get("totals", {}).get("errors", 1)) == 0, {"static": static.get("status"), "tests": tests.get("totals")}, "P1"))

    failures = [row for row in rows if row["status"] == "FAIL"]
    p0_p1 = [row for row in failures if row["severity_if_failed"] in {"P0", "P1"}]
    result = {
        "review_type": "independent-read-only",
        "method": "separate static source review plus exact executed validation evidence",
        "candidate_root": str(ROOT),
        "candidate_file_count": files,
        "candidate_source_tree_sha256": tree_hash,
        "runtime_version": "v0.2.0-rc1",
        "status": "PASS" if not p0_p1 else "FAIL",
        "p0_p1_open": len(p0_p1),
        "findings": rows,
        "limitations": ["Actual model, Human legal, official-source live, ChatGPT live, and production acceptance were not claimed by this review."],
    }
    markdown = "\n".join(
        [
            "# Independent read-only review — IRAN LEGAL AGENT RUNTIME v0.2.0-rc1",
            "",
            f"Candidate root: `{ROOT}`",
            f"Candidate source-tree/content hash: `{tree_hash}`",
            f"Candidate file count: {files}",
            "Method: one separate read-only source/control review bound to the executed deterministic evidence.",
            "",
            "| Review ID | Result | Severity if failed |",
            "|---|---|---|",
            *[f"| {row['id']} | {row['status']} | {row['severity_if_failed']} |" for row in rows],
            "",
            f"P0/P1 open: {len(p0_p1)}",
            f"Review result: {'PASS' if not p0_p1 else 'FAIL'}",
            "",
            "The review does not create Actual-Model, Human legal, Official-source live, ChatGPT live, or production acceptance evidence.",
        ]
    ) + "\n"
    safe_write(output, markdown)
    safe_write(output.with_suffix(".json"), json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not p0_p1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
