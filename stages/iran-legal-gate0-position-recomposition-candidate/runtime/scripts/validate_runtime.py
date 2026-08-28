#!/usr/bin/env python3
"""Deterministic static/runtime release checks; emits JSON evidence."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "chatgpt_bridge" / "src"))

from iran_legal_agent.config import RuntimeConfig  # noqa: E402
from iran_legal_agent.core_adapter import LEGAL_CORE_HASH, LegalCoreAdapter  # noqa: E402
from iran_legal_agent.service import LegalAgentService  # noqa: E402
from iran_legal_agent.tools.catalog import TOOL_CATALOG  # noqa: E402
from iran_legal_agent_bridge.protocol import MCP_TOOLS, PROTOCOL_VERSION  # noqa: E402


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_write(path: Path, text: str) -> None:
    target = path.resolve(strict=False)
    if path.is_symlink() or target.parent.is_symlink():
        raise RuntimeError("validation evidence output must not use a symlink")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp-" + os.urandom(6).hex())
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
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
        self.rows.append({"id": check_id, "status": "Pass" if passed else "Fail", "evidence": evidence})


def make_config(data_root: Path) -> RuntimeConfig:
    defaults = json.loads((ROOT / "config" / "runtime-defaults.json").read_text(encoding="utf-8"))
    from iran_legal_agent.config import RunBudgets
    return RuntimeConfig(
        runtime_root=ROOT,
        data_root=data_root,
        core_root=ROOT / "vendor" / "legal-core" / "v2.0.0-rc2",
        migration_root=ROOT / "migrations",
        database_path=data_root / "validation.sqlite3",
        model_provider="none",
        model_id=None,
        external_tracing=False,
        store_raw_model_content=False,
        api_host="127.0.0.1",
        api_port=0,
        api_token=None,
        official_hosts=(),
        runtime_verified_source_ids=(),
        max_document_bytes=int(defaults["max_document_bytes"]),
        max_archive_uncompressed_bytes=int(defaults["max_archive_uncompressed_bytes"]),
        max_source_response_bytes=int(defaults["max_source_response_bytes"]),
        source_timeout_seconds=2,
        budgets=RunBudgets(**defaults["budgets"]),
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    checks = Checks()

    core = LegalCoreAdapter(ROOT / "vendor" / "legal-core" / "v2.0.0-rc2")
    identity = core.load_core()
    checks.add("core.identity", identity["LEGAL_CORE_HASH"] == LEGAL_CORE_HASH, identity)
    checks.add("core.registry-counts", len(core.list_workflows()) == 48 and len(core.list_source_adapters()) == 38, {"workflows": len(core.list_workflows()), "source_adapters": len(core.list_source_adapters())})

    schema_files = sorted((ROOT / "schemas" / "tools").glob("*.input.schema.json"))
    schema_errors = []
    for path in schema_files:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if value.get("additionalProperties") is not False:
                schema_errors.append(f"{path.name}: additionalProperties")
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            schema_errors.append(f"{path.name}: {type(exc).__name__}")
    checks.add("tools.schemas", len(schema_files) == 58 and not schema_errors, {"count": len(schema_files), "errors": schema_errors})
    checks.add("tools.registry", len(TOOL_CATALOG) == 58 and all(spec.fail_closed_rule and spec.error_codes for spec in TOOL_CATALOG.values()), {"count": len(TOOL_CATALOG)})
    prohibited = ("file_case", "submit", "send", "sign", "pay", "delete_evidence", "shell", "sql")
    unsafe_tools = sorted(tool_id for tool_id in TOOL_CATALOG if any(token in tool_id for token in prohibited))
    checks.add("tools.no-external-action", not unsafe_tools, unsafe_tools)

    source_module = ROOT / "src" / "iran_legal_agent" / "sources.py"
    source_text = source_module.read_text(encoding="utf-8")
    source_binding_markers = (
        "SOURCE_ADAPTER_HOST_UNVERIFIED",
        "SOURCE_ADAPTER_HOST_MISMATCH",
        "_registered_adapter_hosts",
        "SafeRedirectHandler(set(adapter_hosts))",
    )
    missing_source_binding = [marker for marker in source_binding_markers if marker not in source_text]
    checks.add(
        "sources.adapter-host-binding",
        not missing_source_binding,
        {"module": str(source_module.relative_to(ROOT)), "missing_markers": missing_source_binding},
    )

    guardrails = json.loads((ROOT / "config" / "guardrail-coverage-registry.json").read_text(encoding="utf-8"))
    surfaces = {row["surface"] for row in guardrails["coverage"]}
    expected_surfaces = {"user input", "orchestrator", "specialist agent", "function tool", "hosted web search", "file search", "MCP call", "handoff", "untrusted legal/retrieved content", "final output"}
    checks.add("guardrails.surfaces", expected_surfaces == surfaces, {"surfaces": sorted(surfaces)})

    mcp_strict = all(tool["inputSchema"].get("additionalProperties") is False for tool in MCP_TOOLS)
    mcp_safe = all(tool["annotations"].get("destructiveHint") is False and tool["annotations"].get("openWorldHint") is False for tool in MCP_TOOLS)
    checks.add("bridge.contract", len(MCP_TOOLS) == 7 and mcp_strict and mcp_safe and PROTOCOL_VERSION == "2025-11-25", {"tools": len(MCP_TOOLS), "protocol": PROTOCOL_VERSION})

    python_files = sorted([*ROOT.glob("src/**/*.py"), *ROOT.glob("chatgpt_bridge/src/**/*.py"), *ROOT.glob("scripts/*.py")])
    compile_errors: list[str] = []
    unbounded_loops: list[str] = []
    for path in python_files:
        try:
            source = path.read_text(encoding="utf-8")
            compile(source, str(path), "exec")
            tree = ast.parse(source, filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True:
                    unbounded_loops.append(f"{path.relative_to(ROOT)}:{node.lineno}")
        except (OSError, UnicodeError, SyntaxError) as exc:
            compile_errors.append(f"{path.relative_to(ROOT)}: {exc}")
    checks.add("python.compile", not compile_errors, compile_errors)
    checks.add("loops.no-while-true", not unbounded_loops, unbounded_loops)

    unsafe_paths: list[str] = []
    symlinks: list[str] = []
    forbidden_names = {"runtime-data", ".env", ".DS_Store"}
    for path in ROOT.rglob("*"):
        relative = path.relative_to(ROOT).as_posix()
        pure = PurePosixPath(relative)
        if path.is_symlink():
            symlinks.append(relative)
        if pure.is_absolute() or ".." in pure.parts or any(part in forbidden_names for part in pure.parts):
            unsafe_paths.append(relative)
    checks.add("tree.paths", not unsafe_paths and not symlinks, {"unsafe": unsafe_paths, "symlinks": symlinks})

    secret_hits: list[str] = []
    secret_needles = (
        "-----BEGIN " + "PRIVATE KEY-----",
        "sk-" + "proj-",
        "sk-" + "live-",
        "Bearer " + "eyJ",
    )
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix.lower() in {".zip", ".pyc", ".sqlite3", ".png", ".jpg", ".jpeg", ".pdf"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeError, OSError):
            continue
        if any(needle in text for needle in secret_needles):
            secret_hits.append(path.relative_to(ROOT).as_posix())
    checks.add("tree.no-secrets", not secret_hits, secret_hits)

    required_docs = [
        "docs/iran-legal-agent-runtime-specification-v0.1.0-rc1.md",
        "docs/security/iran-legal-agent-runtime-security-threat-model-v0.1.0-rc1.md",
        "docs/evaluation/iran-legal-agent-runtime-evaluation-report-v0.1.0-rc1.md",
        "docs/integration/iran-legal-agent-runtime-chatgpt-integration-guide-v0.1.0-rc1.md",
    ]
    missing_docs = [name for name in required_docs if not (ROOT / name).is_file()]
    checks.add("docs.required", not missing_docs, missing_docs)

    with tempfile.TemporaryDirectory(prefix="iran-legal-static-") as temporary:
        service = LegalAgentService(make_config(Path(temporary)))
        verification = service.verify()
        runtime_ok = (
            verification["database"]["integrity_check"] == "ok"
            and verification["database"]["foreign_key_violations"] == 0
            and verification["tool_count"] == 58
            and verification["external_actions"] is False
        )
        checks.add("runtime.smoke", runtime_ok, verification)

    failed = [row for row in checks.rows if row["status"] == "Fail"]
    output = {
        "record_type": "runtime-static-validation",
        "runtime_version": "0.2.0-rc1",
        "candidate_root": str(ROOT),
        "status": "Pass" if not failed else "Fail",
        "pass": len(checks.rows) - len(failed),
        "fail": len(failed),
        "checks": checks.rows,
        "environment": {"python": sys.version.split()[0], "platform": sys.platform, "pid": os.getpid()},
    }
    rendered = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        safe_write(args.output, rendered)
    print(rendered, end="")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
