from __future__ import annotations

import ast
import hashlib
import json
import re
import unittest
from pathlib import Path

from iran_legal_agent.core_adapter import LEGAL_CORE_HASH, LegalCoreAdapter
from iran_legal_agent.tools.catalog import TOOL_CATALOG

from tests.support import RUNTIME_ROOT


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


class RC2RegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.core_root = RUNTIME_ROOT / "vendor" / "legal-core" / "v2.0.0-rc2"
        self.expanded = self.core_root / "iran-legal-system-director"
        self.adapter = LegalCoreAdapter(self.core_root)

    def test_core_zip_hash_frozen(self) -> None:
        self.assertEqual(sha_file(self.core_root / "iran-legal-system-director-skill-v2.0.0-rc2.zip"), LEGAL_CORE_HASH)

    def test_every_expanded_core_file_matches_integrity(self) -> None:
        integrity = json.loads((self.core_root / "CORE-INTEGRITY.json").read_text(encoding="utf-8"))
        self.assertEqual(len(integrity["files"]), 65)
        for item in integrity["files"]:
            with self.subTest(path=item["path"]):
                path = self.expanded / item["path"]
                self.assertTrue(path.is_file())
                self.assertEqual(path.stat().st_size, item["bytes"])
                self.assertEqual(sha_file(path), item["sha256"])

    def test_workflow_registry_is_unique_and_complete(self) -> None:
        ids = [item["WORKFLOW-ID"] for item in self.adapter.list_workflows()]
        self.assertEqual(len(ids), 48)
        self.assertEqual(len(set(ids)), 48)
        for expected in ("WF-RESEARCH-CURRENT-LAW", "WF-EVIDENCE-MATRIX", "WF-POLICE-STATEMENT-FIRST-CONTACT-001", "WF-EXPERT-REPORT-AUDIT", "WF-ENFORCEMENT-PREFLIGHT"):
            self.assertIn(expected, ids)

    def test_schema_registry_count_and_hashes(self) -> None:
        registry = json.loads((self.expanded / "manifests" / "schema-registry.json").read_text(encoding="utf-8"))
        self.assertEqual(registry["schema_count"], 32)
        for item in registry["schemas"]:
            self.assertEqual(sha_file(self.expanded / item["path"]), item["sha256"])

    def test_source_registry_stays_pending_live(self) -> None:
        status = json.loads((RUNTIME_ROOT / "config" / "source-adapter-status-registry.json").read_text(encoding="utf-8"))
        self.assertEqual(status["adapter_count"], 38)
        self.assertEqual(status["live_adapter_count"], 0)
        self.assertTrue(all(item["SOURCE_ADAPTER_STATUS"] == "Pending" for item in status["adapters"]))

    def test_tool_contract_registry_matches_code(self) -> None:
        registry = json.loads((RUNTIME_ROOT / "config" / "tool-contract-registry.json").read_text(encoding="utf-8"))
        self.assertEqual(registry["tool_count"], 58)
        self.assertEqual({item["tool_id"] for item in registry["tools"]}, set(TOOL_CATALOG))

    def test_all_tool_input_schemas_were_exported(self) -> None:
        paths = list((RUNTIME_ROOT / "schemas" / "tools").glob("*.input.schema.json"))
        self.assertEqual(len(paths), 58)

    def test_guardrail_registry_covers_every_path(self) -> None:
        registry = json.loads((RUNTIME_ROOT / "config" / "guardrail-coverage-registry.json").read_text(encoding="utf-8"))
        surfaces = {item["surface"] for item in registry["coverage"]}
        required = {"user input", "orchestrator", "specialist agent", "function tool", "hosted web search", "file search", "MCP call", "handoff", "final output"}
        self.assertTrue(required.issubset(surfaces))
        self.assertTrue(all(item["test_id"] for item in registry["coverage"]))

    def test_specification_has_all_governing_anchors(self) -> None:
        text = (RUNTIME_ROOT / "docs" / "iran-legal-agent-runtime-specification-v0.1.0-rc1.md").read_text(encoding="utf-8")
        anchors = set(re.findall(r"\[REQ-(\d{2})\] Governing requirement implementation anchor", text))
        self.assertEqual(anchors, {f"{number:02d}" for number in range(39)})

    def test_no_literal_secret_in_source(self) -> None:
        for path in (RUNTIME_ROOT / "src").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertNotRegex(text, r"sk-[A-Za-z0-9]{20,}")
                self.assertNotIn("OPENAI_API_KEY =", text)

    def test_no_unbounded_while_true_in_runtime_or_bridge(self) -> None:
        roots = [RUNTIME_ROOT / "src", RUNTIME_ROOT / "chatgpt_bridge" / "src"]
        for root in roots:
            for path in root.rglob("*.py"):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    with self.subTest(path=path.name, line=getattr(node, "lineno", 0)):
                        self.assertFalse(isinstance(node, ast.While) and isinstance(node.test, ast.Constant) and node.test.value is True)

    def test_migration_and_api_interface_frozen(self) -> None:
        freeze = json.loads((RUNTIME_ROOT / "config" / "interface-freeze-v0.1.0-rc1.json").read_text(encoding="utf-8"))
        self.assertEqual(freeze["tool_count"], 58)
        self.assertEqual(len(freeze["api_operations"]), 9)
        self.assertEqual(len(freeze["chatgpt_bridge_tools"]), 7)
        self.assertTrue((RUNTIME_ROOT / "migrations" / "001_initial.sql").is_file())

    def test_no_consequential_external_action_tool(self) -> None:
        forbidden = {"file_case", "submit_pleading", "send_to_court", "sign", "pay_fee", "delete_evidence", "access_account"}
        self.assertFalse(forbidden.intersection(TOOL_CATALOG))
        for spec in TOOL_CATALOG.values():
            self.assertIn("NO_EXTERNAL_ACTION", spec.guardrails)

    def test_rc2_diagnostics_contract_readable(self) -> None:
        contract = self.adapter.get_diagnostics_contract()
        self.assertEqual(len(contract["references"]), 2)
        self.assertIn("termination", contract["observability"])
