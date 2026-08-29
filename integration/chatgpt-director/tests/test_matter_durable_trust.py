import json
import pathlib
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
import sys
sys.path.insert(0, str(DIRECTOR_DIR))

from case_archive import CaseArchive
from case_ingest import PROTOCOL as INGEST_PROTOCOL
from matter_topology import PROTOCOL as TOPOLOGY_PROTOCOL
from tests.test_case_archive_security_cs1 import make_dir_link
import matter_store as matter_store_module


class MatterDurableTrustTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "cases"
        self.archive = CaseArchive(ROOT, self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _topology(self, title="DURABLE MATTER", refs=None):
        return {"protocol": TOPOLOGY_PROTOCOL,
            "matter": {"mode": "NEW", "new_matter": {"title": title, "aliases": []}},
            "proceeding": {"mode": "NEW", "new_proceeding": {
                "proceeding_type": "CIVIL", "title": title + " proceeding", "status": "OPEN",
                "external_case_numbers": [], "relations": [], "trigger_document_refs": refs or [],
                "participants": [{"entity": {"mode": "NEW", "new_entity": {
                    "entity_type": "PERSON", "canonical_name": title + " PERSON", "aliases": []}},
                    "role_code": "PLAINTIFF", "role_label": "synthetic role"}]}}}

    def _decision(self, name="durable.txt", refs=None):
        raw = self.archive.inbox_root / name
        raw.write_text("durable matter evidence", encoding="utf-8")
        snap = self.archive.capture_inbox_file(name)
        self.archive.observe_snapshot(snap["snapshot_id"])
        return {"protocol": INGEST_PROTOCOL, "source_relative_path": name,
            "snapshot_id": snap["snapshot_id"], "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "NEW_CASE", "reason": "synthetic durable matter",
            "new_case": {"display_name": "DURABLE CASE", "aliases": [], "parties": []},
            "topology": self._topology(refs=refs), "document_category": "EVIDENCE_DOCUMENT",
            "document_title": "Durable evidence", "statements": []}

    def test_crash_after_document_before_matter_intent_recovers_without_orphan(self):
        decision = self._decision("crash-before-matter.txt")
        with mock.patch.object(self.archive._matter_store, "_ensure_durable_intent", side_effect=OSError("synthetic matter intent crash")):
            with self.assertRaisesRegex(OSError, "synthetic matter intent crash"):
                self.archive.commit_ingest(decision)
        recovered = CaseArchive(ROOT, self.root)
        receipts = recovered._ingest_store()["receipts"]
        pending = next(x for x in receipts if x["state"] == "PENDING")
        case = recovered.get(recovered._find_case_created_from_ingest(pending["ingest_id"])["case_id"])["case"]
        self.assertEqual(len([d for d in case["documents"] if d.get("ingest_id") == pending["ingest_id"]]), 1)
        self.assertIsNone(case.get("matter_id"))
        physical = list(self.root.rglob("DOC-*__crash-before-matter.txt"))
        self.assertEqual(len(physical), 1)
        retry = recovered.commit_ingest(decision)
        final_case = recovered.get(retry["case_id"])["case"]
        self.assertEqual(final_case["matter_id"], retry["matter_id"])
        self.assertEqual(len([d for d in final_case["documents"] if d.get("ingest_id") == pending["ingest_id"]]), 1)

    def test_current_document_context_change_is_rejected(self):
        refs = [{"case_id": "CURRENT_CASE", "document_id": "CURRENT_DOCUMENT", "reason": "trigger"}]
        decision = self._decision("context.txt", refs=refs)
        result = self.archive.commit_ingest(decision)
        case = self.archive.get(result["case_id"])["case"]
        ingest_id = self.archive._ingest_id(decision)
        with self.assertRaisesRegex(RuntimeError, "TOPOLOGY_BINDING_REPLAY_MISMATCH|TOPOLOGY_DOCUMENT_CONTEXT_REPLAY_MISMATCH"):
            self.archive._matter_store.bind_case_unlocked(
                case, decision["topology"], binding_id=ingest_id,
                current_document_id=result["document_id"], current_document_sha="b" * 64,
            )

    def test_committed_replay_rejects_trigger_reference_tamper(self):
        refs = [{"case_id": "CURRENT_CASE", "document_id": "CURRENT_DOCUMENT", "reason": "trigger"}]
        decision = self._decision("tamper-ref.txt", refs=refs)
        result = self.archive.commit_ingest(decision)
        got = self.archive.matter_get(result["matter_id"])
        matter_path = pathlib.Path(got["matter_dir"]) / "MATTER.json"
        matter = json.loads(matter_path.read_text(encoding="utf-8"))
        matter["proceedings"][result["proceeding_id"]]["trigger_document_refs"][0]["sha256"] = "b" * 64
        matter_path.write_text(json.dumps(matter, ensure_ascii=False, indent=2), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "TOPOLOGY_COMMITTED_PROCEEDING_PLAN_MISMATCH|TOPOLOGY_COMMITTED_TRIGGER_REFERENCE_MISMATCH"):
            self.archive.commit_ingest(decision)

    def test_projection_tamper_is_rejected_against_durable_authority(self):
        result = self.archive.commit_ingest(self._decision("projection.txt"))
        path = self.archive._matter_store.transactions_path
        store = json.loads(path.read_text(encoding="utf-8"))
        row = next(x for x in store["transactions"] if x["binding_id"])
        row["matter_id"] = "MATTER-20000101-DEADBEEF"
        path.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
        case = self.archive.get(result["case_id"])["case"]
        with self.assertRaisesRegex(RuntimeError, "TOPOLOGY_PROJECTION_DURABLE_MISMATCH"):
            self.archive._matter_store.bind_case_unlocked(
                case, self._topology(), binding_id=self.archive._ingest_id(self._decision) if False else row["binding_id"])

    def _assert_parent_swap_blocked(self, target_leaf: str, name: str):
        decision = self._decision(name)
        real_atomic = matter_store_module.atomic_json
        attempts = []
        external = pathlib.Path(self.tmp.name) / ("external-" + target_leaf.lower())
        external.mkdir()
        def hostile(path, data):
            p = pathlib.Path(path)
            if p.name == target_leaf and not attempts:
                moved = pathlib.Path(self.tmp.name) / ("moved-" + target_leaf.lower())
                try:
                    p.parent.rename(moved)
                    make_dir_link(p.parent, external)
                    attempts.append("SWAPPED")
                except OSError:
                    attempts.append("BLOCKED")
            return real_atomic(path, data)
        with mock.patch.object(matter_store_module, "atomic_json", side_effect=hostile):
            result = self.archive.commit_ingest(decision)
        self.assertEqual(attempts, ["BLOCKED"])
        self.assertEqual([x for x in external.rglob("*") if x.is_file()], [])
        self.assertTrue(self.archive.matter_verify(result["matter_id"])["ok"])

    def test_cs1_matter_directory_swap_during_write_is_blocked(self):
        self._assert_parent_swap_blocked("MATTER.json", "cs1-matter-swap.txt")

    def test_cs1_proceeding_directory_swap_during_write_is_blocked(self):
        self._assert_parent_swap_blocked("PROCEEDING.json", "cs1-proceeding-swap.txt")

    def test_cs1_plan_root_swap_during_intent_source_write_is_blocked(self):
        decision = self._decision("cs1-plan-swap.txt")
        real_atomic = matter_store_module.atomic_json
        attempts = []
        external = pathlib.Path(self.tmp.name) / "external-plan"
        external.mkdir()
        def hostile(path, data):
            p = pathlib.Path(path)
            if p.parent.name == ".matter-plans" and not attempts:
                moved = pathlib.Path(self.tmp.name) / "moved-plans"
                try:
                    p.parent.rename(moved)
                    make_dir_link(p.parent, external)
                    attempts.append("SWAPPED")
                except OSError:
                    attempts.append("BLOCKED")
            return real_atomic(path, data)
        with mock.patch.object(matter_store_module, "atomic_json", side_effect=hostile):
            result = self.archive.commit_ingest(decision)
        self.assertEqual(attempts, ["BLOCKED"])
        self.assertEqual([x for x in external.rglob("*") if x.is_file()], [])
        self.assertTrue(self.archive.matter_verify(result["matter_id"])["ok"])


if __name__ == "__main__":
    unittest.main()
