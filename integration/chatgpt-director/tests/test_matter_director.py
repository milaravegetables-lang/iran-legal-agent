import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from case_director import CaseDirector
from case_ingest import PROTOCOL as INGEST_PROTOCOL
from matter_topology import PROTOCOL as TOPOLOGY_PROTOCOL


class MatterDirectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = os.environ.get("IRAN_LEGAL_CASES_ROOT")
        os.environ["IRAN_LEGAL_CASES_ROOT"] = str(pathlib.Path(self.tmp.name) / "cases")
        self.d = CaseDirector(ROOT)
        self.archive = self.d._archive()

    def tearDown(self):
        if self.old is None: os.environ.pop("IRAN_LEGAL_CASES_ROOT", None)
        else: os.environ["IRAN_LEGAL_CASES_ROOT"] = self.old
        self.tmp.cleanup()

    def _decision(self, name="director-matter.txt"):
        raw = self.archive.inbox_root / name
        raw.write_text("synthetic director matter", encoding="utf-8")
        snap = self.archive.capture_inbox_file(name)
        self.archive.observe_snapshot(snap["snapshot_id"])
        topology = {
            "protocol": TOPOLOGY_PROTOCOL,
            "matter": {"mode": "NEW", "new_matter": {"title": "DIRECTOR MATTER", "aliases": []}},
            "proceeding": {"mode": "NEW", "new_proceeding": {
                "proceeding_type": "CRIMINAL", "title": "Director criminal", "status": "OPEN",
                "external_case_numbers": [], "relations": [], "trigger_document_refs": [],
                "participants": [{"entity": {"mode": "NEW", "new_entity": {
                    "entity_type": "PERSON", "canonical_name": "DIRECTOR PERSON", "aliases": []}},
                    "role_code": "COMPLAINANT", "role_label": "complainant"}],
            }},
        }
        return {"protocol": INGEST_PROTOCOL, "source_relative_path": name,
            "snapshot_id": snap["snapshot_id"], "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "NEW_CASE", "reason": "synthetic director assignment",
            "new_case": {"display_name": "DIRECTOR CASE", "aliases": [], "parties": []},
            "topology": topology, "document_category": "EVIDENCE_DOCUMENT",
            "document_title": "Director document", "statements": []}

    def test_plan_exposes_matter_contract(self):
        plan = self.d.case_review_plan("synthetic topology plan")
        contract = plan["matter_topology_contract"]
        self.assertEqual(contract["protocol"], TOPOLOGY_PROTOCOL)
        self.assertTrue(contract["role_is_proceeding_scoped"])
        self.assertIn("matter_topology", plan["local_case_inventory"])

    def test_matter_state_is_bound_into_plan_hash(self):
        before = self.d.case_review_plan("same synthetic case text")
        result = self.d.archive_commit_ingest({"decision": self._decision()})
        after = self.d.case_review_plan("same synthetic case text")
        self.assertNotEqual(before["plan_hash"], after["plan_hash"])
        self.assertNotEqual(before["local_case_inventory"]["inventory_sha256"], after["local_case_inventory"]["inventory_sha256"])
        self.assertTrue(after["local_case_inventory"]["matter_topology"]["matters"])
        self.assertTrue(self.d.matter_verify({"matter_id": result["matter_id"]})["ok"])
        self.assertTrue(self.d.matter_search({"query": "DIRECTOR PERSON"}))
        self.assertTrue(self.d.entity_search({"query": "DIRECTOR PERSON"}))


if __name__ == "__main__":
    unittest.main()
