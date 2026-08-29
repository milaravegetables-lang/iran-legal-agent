import json
import pathlib
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from case_archive import CaseArchive
from case_ingest import PROTOCOL as INGEST_PROTOCOL
from matter_topology import PROTOCOL as TOPOLOGY_PROTOCOL
from tests.test_case_archive_security_cs1 import make_dir_link, remove_dir_link


class MatterTopologySecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.links = []

    def tearDown(self):
        for link in reversed(self.links):
            try: remove_dir_link(link)
            except OSError: pass
        self.tmp.cleanup()

    def _decision(self, archive, name, matter_id=None):
        src = archive.inbox_root / name
        src.write_text("synthetic security bytes", encoding="utf-8")
        snap = archive.capture_inbox_file(name)
        archive.observe_snapshot(snap["snapshot_id"])
        matter = {"mode": "EXISTING", "matter_id": matter_id} if matter_id else {
            "mode": "NEW", "new_matter": {"title": "SECURITY MATTER", "aliases": []}
        }
        topology = {
            "protocol": TOPOLOGY_PROTOCOL,
            "matter": matter,
            "proceeding": {"mode": "NEW", "new_proceeding": {
                "proceeding_type": "CIVIL", "title": "Security proceeding", "status": "OPEN",
                "external_case_numbers": [], "relations": [], "trigger_document_refs": [],
                "participants": [{
                    "entity": {"mode": "NEW", "new_entity": {"entity_type": "PERSON", "canonical_name": "SECURITY PERSON", "aliases": []}},
                    "role_code": "PLAINTIFF", "role_label": "plaintiff",
                }],
            }},
        }
        return src, {"protocol": INGEST_PROTOCOL, "source_relative_path": name,
            "snapshot_id": snap["snapshot_id"], "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "NEW_CASE", "reason": "synthetic security assignment",
            "new_case": {"display_name": "SECURITY CASE", "aliases": [], "parties": []},
            "topology": topology, "document_category": "EVIDENCE_DOCUMENT", "document_title": "security doc", "statements": []}

    def test_matters_root_junction_is_rejected_on_init(self):
        root = self.base / "cases-root"
        root.mkdir()
        external = self.base / "external-matters"
        external.mkdir()
        link = root / "MATTERS"
        make_dir_link(link, external)
        self.links.append(link)
        with self.assertRaisesRegex(RuntimeError, "MATTERS_ROOT_REPARSE_POINT"):
            CaseArchive(ROOT, root)

    def test_proceedings_root_junction_fails_before_case_or_receipt_mutation(self):
        archive = CaseArchive(ROOT, self.base / "cases")
        _, d1 = self._decision(archive, "first.txt")
        r1 = archive.commit_ingest(d1)
        matter_dir = pathlib.Path(archive.matter_get(r1["matter_id"])["matter_dir"])
        proceedings = matter_dir / "03-Proceedings"
        shutil.rmtree(proceedings)
        external = self.base / "external-proceedings"
        external.mkdir()
        make_dir_link(proceedings, external)
        self.links.append(proceedings)
        before_cases = archive.rebuild_index()["case_count"]
        before_receipts = len(json.loads(archive.ingest_receipts_path.read_text(encoding="utf-8"))["receipts"])
        src, d2 = self._decision(archive, "second.txt", r1["matter_id"])
        with self.assertRaisesRegex(RuntimeError, "PROCEEDINGS_ROOT_REPARSE_POINT"):
            archive.commit_ingest(d2)
        self.assertTrue(src.is_file())
        self.assertEqual(before_cases, archive.rebuild_index()["case_count"])
        after_receipts = len(json.loads(archive.ingest_receipts_path.read_text(encoding="utf-8"))["receipts"])
        self.assertEqual(before_receipts, after_receipts)
        self.assertEqual(list(archive.root.rglob("DOC-*__second.txt")), [])

    def test_entity_registry_reparse_fails_closed(self):
        archive = CaseArchive(ROOT, self.base / "entity-cases")
        archive._matter_store.entity_path.unlink()
        external = self.base / "external-entity"
        external.mkdir()
        link = archive._matter_store.entity_path
        make_dir_link(link, external)
        self.links.append(link)
        with self.assertRaisesRegex(RuntimeError, "ENTITY_REGISTRY_REPARSE_POINT"):
            archive.entity_search("anything")


if __name__ == "__main__":
    unittest.main()
