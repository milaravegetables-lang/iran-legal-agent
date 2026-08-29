import pathlib
import shutil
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


class IntelligentCaseIngestSecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.case_root = self.base / "cases"
        self.archive = CaseArchive(ROOT, self.case_root)
        self.links = []

    def tearDown(self):
        for link in reversed(self.links):
            try:
                remove_dir_link(link)
            except OSError:
                pass
        self.tmp.cleanup()

    def _decision(self, snap, source, case_id):
        return {
            "protocol": PROTOCOL, "source_relative_path": source,
            "snapshot_id": snap["snapshot_id"], "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "EXISTING_CASE", "reason": "Synthetic safe assignment.",
            "case_id": case_id,
            "topology": {"protocol": TOPOLOGY_PROTOCOL, "matter": {"mode": "NEW", "new_matter": {"title": "SECURITY SYNTHETIC MATTER", "aliases": []}}, "proceeding": {"mode": "NEW", "new_proceeding": {"proceeding_type": "CIVIL", "title": "Security synthetic proceeding", "status": "OPEN", "external_case_numbers": [], "relations": [], "trigger_document_refs": [], "participants": [{"entity": {"mode": "NEW", "new_entity": {"entity_type": "PERSON", "canonical_name": "SECURITY PERSON", "aliases": []}}, "role_code": "PLAINTIFF", "role_label": "plaintiff"}]}}},
            "document_category": "COURT_JUDGMENT", "document_title": "Synthetic judgment", "statements": [],
        }

    def test_processed_queue_cannot_be_recaptured_as_active_inbox(self):
        f = self.archive.processed_root / "old.txt"
        f.write_text("processed bytes", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "INBOX_PATH_NOT_ACTIVE"):
            self.archive.capture_inbox_file("PROCESSED/old.txt")

    def test_workspace_category_junction_is_rejected(self):
        made = self.archive.create("SECURITY SYNTHETIC CASE")
        case = self.archive.get(made["case_id"])["case"]
        workspace = self.case_root / made["case_id"] / case["workspace_folder"]
        category = workspace / "02-Court-Documents" / "Judgments"
        shutil.rmtree(category)
        external = self.base / "external-judgments"
        external.mkdir()
        make_dir_link(category, external)
        self.links.append(category)
        src = self.archive.inbox_root / "attack.txt"
        src.write_text("synthetic bytes", encoding="utf-8")
        snap = self.archive.capture_inbox_file("attack.txt")
        self.archive.observe_snapshot(snap["snapshot_id"])
        with self.assertRaisesRegex(RuntimeError, "CASE_WORKSPACE_CATEGORY_REPARSE_POINT"):
            self.archive.commit_ingest(self._decision(snap, "attack.txt", made["case_id"]))

    def test_processed_queue_junction_escape_is_rejected(self):
        shutil.rmtree(self.archive.processed_root)
        external = self.base / "external-processed"
        external.mkdir()
        make_dir_link(self.archive.processed_root, external)
        self.links.append(self.archive.processed_root)
        src = self.archive.inbox_root / "queue.txt"
        src.write_text("queue bytes", encoding="utf-8")
        snap = self.archive.capture_inbox_file("queue.txt")
        self.archive.observe_snapshot(snap["snapshot_id"])
        decision = {
            "protocol": PROTOCOL,
            "source_relative_path": "queue.txt",
            "snapshot_id": snap["snapshot_id"],
            "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "NOT_RELEVANT",
            "reason": "Synthetic non-case input.",
            "statements": [],
        }
        with self.assertRaisesRegex(RuntimeError, "INGEST_QUEUE_REPARSE_POINT"):
            self.archive.commit_ingest(decision)


if __name__ == "__main__":
    unittest.main()
