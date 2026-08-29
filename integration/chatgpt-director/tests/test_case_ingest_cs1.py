import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from case_archive import CaseArchive
from case_ingest import PROTOCOL
from matter_topology import PROTOCOL as TOPOLOGY_PROTOCOL
from tests.test_case_archive_security_cs1 import make_dir_link, remove_dir_link


class IntelligentCaseIngestCS1Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.archive = CaseArchive(ROOT, self.base / "cases")
        self.links = []

    def tearDown(self):
        for link in reversed(self.links):
            try: remove_dir_link(link)
            except OSError: pass
        self.tmp.cleanup()
    def _snapshot(self, name="raw.txt", text="synthetic bytes"):
        src = self.archive.inbox_root / name
        src.write_text(text, encoding="utf-8")
        snap = self.archive.capture_inbox_file(name)
        self.archive.observe_snapshot(snap["snapshot_id"])
        return src, snap

    def _not_relevant(self, snap, name="raw.txt"):
        return {
            "protocol": PROTOCOL,
            "source_relative_path": name,
            "snapshot_id": snap["snapshot_id"],
            "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "NOT_RELEVANT",
            "reason": "Synthetic non-case material.",
            "statements": [],
        }

    def _new_case(self, snap, name="raw.txt"):
        d = self._not_relevant(snap, name)
        d.update({
            "disposition": "NEW_CASE",
            "reason": "Synthetic identifiers support assignment.",
            "new_case": {"display_name": "CS1 SYNTHETIC MATTER", "aliases": [], "parties": []},
            "topology": {
                "protocol": TOPOLOGY_PROTOCOL,
                "matter": {"mode": "NEW", "new_matter": {"title": "CS1 SYNTHETIC MATTER", "aliases": []}},
                "proceeding": {"mode": "NEW", "new_proceeding": {
                    "proceeding_type": "CIVIL", "title": "CS1 synthetic proceeding", "status": "OPEN",
                    "external_case_numbers": [], "relations": [], "trigger_document_refs": [],
                    "participants": [{"entity": {"mode": "NEW", "new_entity": {"entity_type": "PERSON", "canonical_name": "ALPHA PERSON", "aliases": []}}, "role_code": "PLAINTIFF", "role_label": "synthetic plaintiff"}]
                }}
            },
            "document_category": "EVIDENCE_DOCUMENT",
            "document_title": "Synthetic evidence",
        })
        return d
    def test_queue_names_are_case_insensitive(self):
        for name in ("processed/old.txt", "unresolved/old.txt", "PrOcEsSeD/old.txt"):
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, "INBOX_PATH_NOT_ACTIVE"):
                    self.archive.capture_inbox_file(name)

    def test_precreated_queue_target_reparse_is_rejected(self):
        src, snap = self._snapshot("target.txt")
        decision = self._not_relevant(snap, "target.txt")
        ingest_id = self.archive._ingest_id(decision)
        target = self.archive._queue_target("target.txt", self.archive.processed_root, ingest_id)
        target.parent.mkdir(parents=True, exist_ok=True)
        external = self.base / "external-target"
        external.mkdir()
        make_dir_link(target, external)
        self.links.append(target)
        with self.assertRaisesRegex(RuntimeError, "INGEST_QUEUE_TARGET_REPARSE_POINT"):
            self.archive.commit_ingest(decision)
        self.assertTrue(src.is_file())

    def test_precreated_regular_target_does_not_fake_move(self):
        src, snap = self._snapshot("collision.txt")
        decision = self._not_relevant(snap, "collision.txt")
        ingest_id = self.archive._ingest_id(decision)
        target = self.archive._queue_target("collision.txt", self.archive.processed_root, ingest_id)
        target.write_bytes(src.read_bytes())
        with self.assertRaisesRegex(RuntimeError, "INGEST_QUEUE_TARGET_COLLISION"):
            self.archive.commit_ingest(decision)
        self.assertTrue(src.is_file())
    def test_crash_after_move_recovers_from_pending_receipt(self):
        src, snap = self._snapshot("recover.txt")
        decision = self._new_case(snap, "recover.txt")
        original = self.archive._persist_ingest_receipt
        injected = {"done": False}

        def fail_once(store, receipt):
            if receipt.get("state") == "COMMITTED" and not injected["done"]:
                injected["done"] = True
                raise RuntimeError("INJECTED_AFTER_MOVE_BEFORE_RECEIPT")
            return original(store, receipt)

        self.archive._persist_ingest_receipt = fail_once
        with self.assertRaisesRegex(RuntimeError, "INJECTED_AFTER_MOVE_BEFORE_RECEIPT"):
            self.archive.commit_ingest(decision)
        self.assertFalse(src.exists())
        store = json.loads(self.archive.ingest_receipts_path.read_text(encoding="utf-8"))
        self.assertEqual(store["receipts"][0]["state"], "PENDING")
        cases = self.archive.rebuild_index()
        self.assertEqual(cases["case_count"], 1)

        self.archive._persist_ingest_receipt = original
        result = self.archive.commit_ingest(decision)
        self.assertEqual(result["state"], "COMMITTED")
        self.assertFalse(result["deduplicated"])
        case = self.archive.get(result["case_id"])["case"]
        self.assertEqual(len(case["documents"]), 1)
        self.assertEqual(len(case["events"]), 1)
        matter = self.archive.matter_get(result["matter_id"])["matter"]
        self.assertEqual(len(matter["proceedings"]), 1)
        self.assertTrue(self.archive.matter_verify(result["matter_id"])["ok"])


if __name__ == "__main__":
    unittest.main()
