from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from iran_legal_agent.core_adapter import LEGAL_CORE_HASH, LegalCoreAdapter
from iran_legal_agent.errors import CoreIntegrityError, ValidationError

from tests.support import RUNTIME_ROOT


class CoreAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.core_root = RUNTIME_ROOT / "vendor" / "legal-core" / "v2.0.0-rc2"
        self.adapter = LegalCoreAdapter(self.core_root)

    def test_exact_identity_loads(self) -> None:
        identity = self.adapter.load_core()
        self.assertEqual(identity["LEGAL_CORE_HASH"], LEGAL_CORE_HASH)
        self.assertEqual(identity["COMPATIBILITY_STATUS"], "VERIFIED_COMPATIBLE")

    def test_registry_counts(self) -> None:
        self.assertEqual(len(self.adapter.list_workflows()), 48)
        integrity = json.loads((self.core_root / "CORE-INTEGRITY.json").read_text(encoding="utf-8"))
        self.assertEqual(integrity["expanded_member_count"], 65)

    def test_workflow_gate_edge_access(self) -> None:
        workflow = self.adapter.get_workflow("WF-RESEARCH-CURRENT-LAW")
        self.assertIn("REQUIRED-GATES", workflow)
        self.assertTrue(self.adapter.get_required_edges([workflow["WORKFLOW-ID"]]))

    def test_unknown_workflow_fails_explicitly(self) -> None:
        with self.assertRaises(ValidationError) as caught:
            self.adapter.get_workflow("WF-NOT-REAL")
        self.assertEqual(caught.exception.code, "CORE_WORKFLOW_UNKNOWN")

    def test_schema_hash_is_rechecked(self) -> None:
        schema = self.adapter.get_schema("case")
        self.assertIsInstance(schema, dict)

    def test_police_contract_preserved(self) -> None:
        contract = self.adapter.get_police_first_contact_contract()
        self.assertEqual(contract["workflow"]["WORKFLOW-ID"], "WF-POLICE-STATEMENT-FIRST-CONTACT-001")

    def test_pre_draft_missing_sets_are_visible(self) -> None:
        result = self.adapter.validate_pre_draft_state(["WF-EVIDENCE-MATRIX"], [], [])
        self.assertFalse(result["valid"])
        self.assertTrue(result["missing_gates"])
        self.assertTrue(result["missing_edges"])

    def test_changed_core_file_blocks_loader(self) -> None:
        with tempfile.TemporaryDirectory(prefix="core-copy-") as directory:
            copied = Path(directory) / "v2.0.0-rc2"
            shutil.copytree(self.core_root, copied)
            target = copied / "iran-legal-system-director" / "SKILL.md"
            target.write_text(target.read_text(encoding="utf-8") + "\nmutation\n", encoding="utf-8")
            with self.assertRaises(CoreIntegrityError):
                LegalCoreAdapter(copied).load_core()

    def test_source_adapters_are_registry_records(self) -> None:
        adapters = self.adapter.list_source_adapters()
        self.assertEqual(len(adapters), 38)
        self.assertTrue(all("adapter_id" in item for item in adapters))
