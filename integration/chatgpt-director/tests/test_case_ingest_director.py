import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from case_director import CaseDirector
from case_ingest import PROTOCOL
from matter_topology import PROTOCOL as TOPOLOGY_PROTOCOL


class IntelligentCaseIngestDirectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_root = os.environ.get("IRAN_LEGAL_CASES_ROOT")
        os.environ["IRAN_LEGAL_CASES_ROOT"] = str(pathlib.Path(self.tmp.name) / "cases")
        self.d = CaseDirector(ROOT)

    def tearDown(self):
        if self.old_root is None:
            os.environ.pop("IRAN_LEGAL_CASES_ROOT", None)
        else:
            os.environ["IRAN_LEGAL_CASES_ROOT"] = self.old_root
        self.tmp.cleanup()

    def test_plan_exposes_ingest_contract(self):
        plan = self.d.case_review_plan("synthetic case intake")
        c = plan["intelligent_case_ingest_contract"]
        self.assertEqual(c["protocol"], PROTOCOL)
        self.assertTrue(plan["local_evidence_contract"]["raw_intake_bytes_must_remain_preserved"])
        self.assertTrue(plan["local_evidence_contract"]["processed_raw_intake_may_move_only_via_hash_bound_ingest_receipt"])

    def test_director_commit_ingest_e2e(self):
        raw = self.d._archive().inbox_root / "director.txt"
        raw.write_text("synthetic director intake", encoding="utf-8")
        plan = self.d.case_review_plan("synthetic case intake")
        row = plan["local_case_inventory"]["inbox_files"][0]
        decision = {
            "protocol": PROTOCOL,
            "source_relative_path": "director.txt",
            "snapshot_id": row["snapshot_id"],
            "snapshot_sha256": row["snapshot_sha256"],
            "disposition": "NEW_CASE",
            "reason": "Synthetic identifiers support a new case.",
            "new_case": {"display_name": "DIRECTOR SYNTHETIC CASE", "aliases": [], "parties": [], "summary": "synthetic"},
            "topology": {
                "protocol": TOPOLOGY_PROTOCOL,
                "matter": {"mode": "NEW", "new_matter": {"title": "DIRECTOR SYNTHETIC MATTER", "aliases": []}},
                "proceeding": {"mode": "NEW", "new_proceeding": {
                    "proceeding_type": "CIVIL", "title": "Director synthetic proceeding", "status": "OPEN",
                    "external_case_numbers": [], "relations": [], "trigger_document_refs": [],
                    "participants": [{"entity": {"mode": "NEW", "new_entity": {"entity_type": "PERSON", "canonical_name": "ALPHA PERSON", "aliases": []}}, "role_code": "PLAINTIFF", "role_label": "synthetic plaintiff"}]
                }}
            },
            "document_category": "EVIDENCE_DOCUMENT",
            "document_title": "Synthetic evidence",
            "statements": [],
        }
        result = self.d.archive_commit_ingest({"decision": decision})
        self.assertRegex(result["archive_number"], r"^IRL-\d{4}-\d{6}$")
        self.assertFalse(raw.exists())
        self.assertEqual(self.d.local_case_inventory()["inbox_files"], [])
        self.assertTrue(self.d.archive_verify({"case_id": result["case_id"]})["ok"])


if __name__ == "__main__":
    unittest.main()
