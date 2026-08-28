"""Binding and preservation regression tests for the reconciled candidate.

These gate the reconciliation invariants: the FULL runtime stays byte-identical,
its registries keep their exact identity, and the current rc2 legal baseline
stays bound to exact bytes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
import unittest

CANDIDATE_ROOT = Path(__file__).resolve().parents[2]
RUNTIME = CANDIDATE_ROOT / "runtime"
RECON = CANDIDATE_ROOT / "reconciliation"
for entry in (RECON / "src", RUNTIME / "src"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from iran_legal_reconciliation.binding import verify_legal_baseline  # noqa: E402

WORKSPACE = Path(r"C:\Users\milad\Desktop\q\حقوقی")
MANIFEST = WORKSPACE / "runtime" / "current-source-manifest.json"
CORE = RUNTIME / "vendor" / "legal-core" / "v2.0.0-rc2" / "iran-legal-system-director"

PROJECT_INSTRUCTIONS_SHA256 = "41415241ba690b359a2b28b8839f27cdb0f7258501ec382539b8ae833048b08d"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class SourceBindingTests(unittest.TestCase):
    def test_project_instructions_and_all_sources_bind(self) -> None:
        result = verify_legal_baseline(WORKSPACE, MANIFEST)
        self.assertTrue(result.bound, result.to_dict())
        self.assertEqual(result.source_count_expected, 20)
        self.assertEqual(result.source_count_verified, 20)
        self.assertEqual(result.project_instructions_actual, PROJECT_INSTRUCTIONS_SHA256)
        self.assertEqual(result.mismatches, [])
        self.assertEqual(result.missing, [])

    def test_binding_detects_a_mutated_source(self) -> None:
        """A single altered byte in any bound source must break the binding."""
        import shutil
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            clone = Path(tmp) / "baseline"
            shutil.copytree(WORKSPACE / "project-sources", clone / "project-sources")
            shutil.copy2(
                WORKSPACE / "iran-legal-project-instructions-v2.0.0-rc2.md",
                clone / "iran-legal-project-instructions-v2.0.0-rc2.md",
            )
            target = next((clone / "project-sources").glob("*.md"))
            target.write_bytes(target.read_bytes() + b"\n<!-- tamper -->\n")

            result = verify_legal_baseline(clone, MANIFEST)
            self.assertFalse(result.bound)
            self.assertEqual(len(result.mismatches), 1)


class PreservationTests(unittest.TestCase):
    def test_tool_contract_surface_is_exactly_58(self) -> None:
        registry = load(RUNTIME / "config" / "tool-contract-registry.json")
        self.assertEqual(registry["tool_count"], 58)
        self.assertEqual(len(registry["tools"]), 58)
        self.assertEqual(len({t["tool_id"] for t in registry["tools"]}), 58)

        freeze = load(RUNTIME / "config" / "interface-freeze-v0.3.0-rc2.json")
        self.assertEqual(freeze["runtime_tool_count"], 58)

        from iran_legal_agent.tools.catalog import TOOL_CATALOG

        self.assertEqual(len(TOOL_CATALOG), 58)

    def test_workflow_registry_is_exactly_48_and_unmodified(self) -> None:
        registry = load(CORE / "manifests" / "workflow-registry.json")
        self.assertEqual(len(registry["workflows"]), 48)
        self.assertEqual(registry["workflowCount"], 48)
        self.assertEqual(len({w["WORKFLOW-ID"] for w in registry["workflows"]}), 48)

        classification = load(RECON / "workflow-classification.json")
        self.assertEqual(classification["registry_workflow_count"], 48)
        self.assertEqual(classification["workflows_rewritten"], 0)
        self.assertEqual(classification["workflows_generated"], 0)
        self.assertEqual(len(classification["workflows"]), 48)
        registry_ids = {w["WORKFLOW-ID"] for w in registry["workflows"]}
        classified_ids = {w["WORKFLOW-ID"] for w in classification["workflows"]}
        self.assertEqual(registry_ids, classified_ids)
        for row in classification["workflows"]:
            self.assertIn(
                row["CLASSIFICATION"],
                {
                    "SUPPORTED",
                    "PARTIALLY_SUPPORTED",
                    "SOURCE_UPDATE_REQUIRED",
                    "HISTORICAL_ONLY",
                    "CONFLICTING",
                    "NOT_ASSESSED",
                },
            )

    def test_source_adapter_registries_are_exactly_38(self) -> None:
        runtime_adapters = load(RUNTIME / "config" / "source-adapter-status-registry.json")
        core_adapters = load(CORE / "manifests" / "source-adapter-registry.json")
        self.assertEqual(runtime_adapters["adapter_count"], 38)
        self.assertEqual(len(runtime_adapters["adapters"]), 38)
        self.assertEqual(core_adapters["adapter_count"], 38)
        self.assertEqual(len(core_adapters["adapters"]), 38)

    def test_no_adapter_is_silently_live(self) -> None:
        adapters = load(RUNTIME / "config" / "source-adapter-status-registry.json")
        self.assertEqual(adapters["live_adapter_count"], 0)
        live = [a for a in adapters["adapters"] if a.get("runtime_access_verified") is True]
        self.assertEqual(live, [])

    def test_persistence_remains_sqlite(self) -> None:
        migrations = sorted(p.name for p in (RUNTIME / "migrations").glob("*.sql"))
        self.assertEqual(migrations, ["001_initial.sql", "002_source_watch_identity.sql"])
        defaults = load(RUNTIME / "config" / "runtime-defaults.json")
        self.assertTrue(str(defaults["database_filename"]).endswith(".sqlite3"))

    def test_model_provider_is_not_hardcoded(self) -> None:
        from iran_legal_agent.model_provider import build_model_provider

        self.assertTrue(callable(build_model_provider))
        defaults = load(RUNTIME / "config" / "runtime-defaults.json")
        self.assertIn("provider", defaults["model"])

    def test_baseline_preservation_record_is_byte_identical(self) -> None:
        record = load(RECON / "preservation-record.json")
        identity = record["baseline_byte_identity"]
        self.assertEqual(identity["PRESERVATION_STATUS"], "BYTE_IDENTICAL")
        self.assertEqual(identity["files_changed"], [])
        self.assertEqual(identity["files_added"], [])
        self.assertEqual(identity["files_removed"], [])
        self.assertEqual(identity["file_count"], 256)
        self.assertFalse(record["persistence"]["json_backport_performed"])

    def test_reconciliation_additions_live_outside_the_baseline(self) -> None:
        record = load(RECON / "preservation-record.json")
        for path in record["additions_outside_baseline"]:
            self.assertTrue(path.startswith("reconciliation/"), path)


class CursorIntegrationTests(unittest.TestCase):
    def test_cursor_skill_and_agent_exist_and_are_not_duplicated(self) -> None:
        skills = list((WORKSPACE / ".cursor" / "skills").glob("*/SKILL.md"))
        agents = list((WORKSPACE / ".cursor" / "agents").glob("*.md"))
        self.assertEqual(len(skills), 1, [str(p) for p in skills])
        self.assertEqual(len(agents), 1, [str(p) for p in agents])

    def test_cursor_agent_targets_the_reconciled_full_runtime(self) -> None:
        agent = (WORKSPACE / ".cursor" / "agents" / "iran-legal-agent.md").read_text(encoding="utf-8")
        self.assertIn("iran_legal_reconciliation.runtime_entry", agent)
        self.assertIn("0.3.0-rc2", agent)
        self.assertNotIn("runtime.engine.cli", agent)

    def test_cursor_agent_retains_read_only_fallback(self) -> None:
        agent = (WORKSPACE / ".cursor" / "agents" / "iran-legal-agent.md").read_text(encoding="utf-8")
        self.assertIn("RUNTIME: UNAVAILABLE", agent)


if __name__ == "__main__":
    unittest.main()
