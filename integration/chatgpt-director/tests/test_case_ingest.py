import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from case_archive import CaseArchive
from case_ingest import PROTOCOL, STATEMENT_VERIFICATION, case_ingest_contract
from matter_topology import PROTOCOL as TOPOLOGY_PROTOCOL


class IntelligentCaseIngestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.case_root = pathlib.Path(self.tmp.name) / "cases"
        self.archive = CaseArchive(ROOT, self.case_root)

    def tearDown(self):
        self.tmp.cleanup()

    def _snapshot(self, name="raw.txt", text="synthetic intake evidence"):
        src = self.archive.inbox_root / name
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text(text, encoding="utf-8")
        snap = self.archive.capture_inbox_file(name.replace("\\", "/"))
        self.archive.observe_snapshot(snap["snapshot_id"])
        return src, snap

    def _new_case_decision(self, snap, name="raw.txt"):
        return {
            "protocol": PROTOCOL,
            "source_relative_path": name,
            "snapshot_id": snap["snapshot_id"],
            "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "NEW_CASE",
            "reason": "Synthetic content and identifiers support a new case assignment.",
            "new_case": {
                "display_name": "ALPHA v BETA",
                "aliases": ["ALPHA-BETA"],
                "parties": [{"name": "ALPHA PERSON", "role": "client"}, {"name": "BETA PERSON", "role": "opposing party"}],
                "summary": "Synthetic case for deterministic ingest testing.",
            },
            "topology": {
                "protocol": TOPOLOGY_PROTOCOL,
                "matter": {"mode": "NEW", "new_matter": {"title": "SYNTHETIC MATTER", "aliases": []}},
                "proceeding": {"mode": "NEW", "new_proceeding": {
                    "proceeding_type": "CIVIL", "title": "Synthetic civil proceeding", "status": "OPEN",
                    "external_case_numbers": [], "relations": [], "trigger_document_refs": [],
                    "participants": [{"entity": {"mode": "NEW", "new_entity": {"entity_type": "PERSON", "canonical_name": "ALPHA PERSON", "aliases": []}}, "role_code": "PLAINTIFF", "role_label": "synthetic plaintiff"}]
                }}
            },
            "document_category": "COURT_JUDGMENT",
            "document_title": "Synthetic judgment",
            "document_description": "Synthetic fixture only.",
            "statements": [{
                "statement_type": "CLIENT_STATEMENT",
                "speaker_name": "ALPHA PERSON",
                "role": "client",
                "text": "The client states a synthetic allegation.",
                "verification_status": STATEMENT_VERIFICATION,
                "source_anchor": {
                    "snapshot_id": snap["snapshot_id"],
                    "snapshot_sha256": snap["snapshot_sha256"],
                    "locator": "synthetic document statement section",
                },
            }],
        }

    def test_contract_declares_safe_intake_behavior(self):
        c = case_ingest_contract()
        self.assertEqual(c["protocol"], PROTOCOL)
        self.assertTrue(c["raw_bytes_must_be_preserved"])
        self.assertTrue(c["ambiguous_assignment_must_not_mutate_case"])
        self.assertFalse(c["established_fact_promotion_allowed"])
        self.assertIn("COURT_JUDGMENT", c["document_categories"])

    def test_new_case_ingest_creates_archive_number_workspace_and_statement(self):
        src, snap = self._snapshot()
        decision = self._new_case_decision(snap)
        result = self.archive.commit_ingest(decision)
        self.assertFalse(result["deduplicated"])
        self.assertRegex(result["archive_number"], r"^IRL-\d{4}-\d{6}$")
        self.assertFalse(src.exists())
        self.assertTrue(pathlib.Path(result["queue_path"]).is_file())
        case = self.archive.get(result["case_id"])["case"]
        self.assertEqual(case["archive_number"], result["archive_number"])
        self.assertIn(result["archive_number"], case["workspace_folder"])
        self.assertEqual(case["statements"][0]["verification_status"], STATEMENT_VERIFICATION)
        self.assertEqual(case["statements"][0]["statement_type"], "CLIENT_STATEMENT")
        doc = case["documents"][0]
        self.assertEqual(doc["document_category"], "COURT_JUDGMENT")
        self.assertIn("02-Court-Documents", doc["local_path"])
        self.assertIn("Judgments", doc["local_path"])

        md = self.archive.get(result["case_id"])["case_md"]
        self.assertIn(result["archive_number"], md)
        self.assertIn("CLIENT_STATEMENT", md)
        self.assertIn(STATEMENT_VERIFICATION, md)
        self.assertTrue(self.archive.verify(result["case_id"])["ok"])
        inv = self.archive.inventory()
        rec = next(x for x in inv["case_archives"] if x["case_id"] == result["case_id"])
        self.assertEqual(len(rec["documents"]), 1)
        self.assertEqual(inv["inbox_files"], [])

    def test_ingest_is_idempotent(self):
        _, snap = self._snapshot()
        decision = self._new_case_decision(snap)
        first = self.archive.commit_ingest(decision)
        second = self.archive.commit_ingest(decision)
        self.assertTrue(second["deduplicated"])
        self.assertEqual(first["ingest_id"], second["ingest_id"])
        self.assertEqual(first["case_id"], second["case_id"])
        case = self.archive.get(first["case_id"])["case"]
        self.assertEqual(len(case["documents"]), 1)
        self.assertEqual(len(case["statements"]), 1)

    def test_existing_case_ingest_uses_existing_archive_number(self):
        made = self.archive.create("EXISTING SYNTHETIC CASE")
        _, snap = self._snapshot("existing.txt")
        decision = self._new_case_decision(snap, "existing.txt")
        decision["disposition"] = "EXISTING_CASE"
        decision["case_id"] = made["case_id"]
        decision.pop("new_case")
        result = self.archive.commit_ingest(decision)
        self.assertEqual(result["case_id"], made["case_id"])
        self.assertEqual(result["archive_number"], made["archive_number"])

    def test_unresolved_moves_raw_without_case_mutation(self):
        src, snap = self._snapshot("ambiguous.txt")
        before = self.archive.rebuild_index()["case_count"]
        decision = {
            "protocol": PROTOCOL,
            "source_relative_path": "ambiguous.txt",
            "snapshot_id": snap["snapshot_id"],
            "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "UNRESOLVED",
            "reason": "Synthetic identifiers are insufficient for safe assignment.",
            "statements": [],
        }
        result = self.archive.commit_ingest(decision)
        self.assertIsNone(result["case_id"])
        self.assertFalse(src.exists())
        self.assertIn("UNRESOLVED", result["queue_path"])
        self.assertEqual(before, self.archive.rebuild_index()["case_count"])
        self.assertEqual(self.archive.inventory()["inbox_files"], [])

    def test_archive_numbers_are_unique_and_monotonic(self):
        _, snap1 = self._snapshot("one.txt")
        r1 = self.archive.commit_ingest(self._new_case_decision(snap1, "one.txt"))
        _, snap2 = self._snapshot("two.txt")
        d2 = self._new_case_decision(snap2, "two.txt")
        d2["new_case"]["display_name"] = "GAMMA v DELTA"
        r2 = self.archive.commit_ingest(d2)
        self.assertNotEqual(r1["archive_number"], r2["archive_number"])
        self.assertEqual(int(r2["archive_number"].rsplit("-", 1)[-1]), int(r1["archive_number"].rsplit("-", 1)[-1]) + 1)

    def test_statement_cannot_be_promoted_to_established_fact(self):
        _, snap = self._snapshot("promotion.txt")
        decision = self._new_case_decision(snap, "promotion.txt")
        decision["statements"][0]["verification_status"] = "ESTABLISHED_FACT"
        with self.assertRaisesRegex(ValueError, "INGEST_DECISION_INVALID"):
            self.archive.commit_ingest(decision)

    def test_raw_source_mutation_after_snapshot_fails(self):
        src, snap = self._snapshot("mutated.txt")
        decision = self._new_case_decision(snap, "mutated.txt")
        src.write_text("changed after snapshot", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "INGEST_RAW_SOURCE_HASH_MISMATCH"):
            self.archive.commit_ingest(decision)

    def test_processed_and_unresolved_files_are_not_active_inventory(self):
        (self.archive.processed_root / "old").mkdir(parents=True)
        (self.archive.processed_root / "old" / "done.txt").write_text("done", encoding="utf-8")
        (self.archive.unresolved_root / "old").mkdir(parents=True)
        (self.archive.unresolved_root / "old" / "unknown.txt").write_text("unknown", encoding="utf-8")
        active = self.archive.inventory()["inbox_files"]
        self.assertEqual(active, [])


if __name__ == "__main__":
    unittest.main()
