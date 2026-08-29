import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from case_archive import CaseArchive
from case_ingest import PROTOCOL as INGEST_PROTOCOL
from matter_topology import PROTOCOL as TOPOLOGY_PROTOCOL, matter_topology_contract


class MatterProceedingTopologyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "cases"
        self.archive = CaseArchive(ROOT, self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _snapshot(self, name, text="synthetic legal material"):
        src = self.archive.inbox_root / name
        src.write_text(text, encoding="utf-8")
        snap = self.archive.capture_inbox_file(name)
        self.archive.observe_snapshot(snap["snapshot_id"])
        return snap

    def _new_entity(self, name):
        return {"mode": "NEW", "new_entity": {"entity_type": "PERSON", "canonical_name": name, "aliases": []}}

    def _new_topology(self, matter_title, proceeding_type, proceeding_title, participants, matter_id=None, relations=None, refs=None, numbers=None):
        matter = {"mode": "EXISTING", "matter_id": matter_id} if matter_id else {
            "mode": "NEW", "new_matter": {"title": matter_title, "aliases": [], "summary": "synthetic matter"}
        }
        return {
            "protocol": TOPOLOGY_PROTOCOL,
            "matter": matter,
            "proceeding": {"mode": "NEW", "new_proceeding": {
                "proceeding_type": proceeding_type,
                "title": proceeding_title,
                "status": "OPEN",
                "external_case_numbers": numbers or [],
                "participants": participants,
                "relations": relations or [],
                "trigger_document_refs": refs or [],
            }},
        }

    def _decision(self, name, snap, title, topology, category="EVIDENCE_DOCUMENT"):
        return {
            "protocol": INGEST_PROTOCOL, "source_relative_path": name,
            "snapshot_id": snap["snapshot_id"], "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "NEW_CASE", "reason": "Synthetic identifiers support assignment.",
            "new_case": {"display_name": title, "aliases": [], "parties": [], "summary": "synthetic"},
            "topology": topology,
            "document_category": category,
            "document_title": title + " document",
            "statements": [],
        }

    def _commit(self, name, title, topology, category="EVIDENCE_DOCUMENT"):
        snap = self._snapshot(name)
        return self.archive.commit_ingest(self._decision(name, snap, title, topology, category))

    def test_contract_requires_proceeding_scoped_roles(self):
        c = matter_topology_contract()
        self.assertEqual(c["protocol"], TOPOLOGY_PROTOCOL)
        self.assertTrue(c["role_is_proceeding_scoped"])
        self.assertTrue(c["entity_role_storage_forbidden"])
        self.assertTrue(c["same_entity_may_have_different_roles_across_proceedings"])
        self.assertTrue(c["case_archive_remains_canonical_document_store"])

    def test_criminal_to_civil_preserves_identity_and_changes_role(self):
        criminal = self._new_topology(
            "ALPHA-BETA UNDERLYING MATTER", "CRIMINAL", "Synthetic criminal complaint",
            [
                {"entity": self._new_entity("ALPHA PERSON"), "role_code": "COMPLAINANT", "role_label": "complainant"},
                {"entity": self._new_entity("BETA PERSON"), "role_code": "ACCUSED", "role_label": "accused"},
            ], numbers=["SYN-CR-001"],
        )
        r1 = self._commit("criminal.txt", "CRIMINAL CASE", criminal, "COURT_JUDGMENT")
        matter = self.archive.matter_get(r1["matter_id"])["matter"]
        p1 = matter["proceedings"][r1["proceeding_id"]]
        alpha = next(x["entity_id"] for x in p1["participants"] if x["role_code"] == "COMPLAINANT")
        beta = next(x["entity_id"] for x in p1["participants"] if x["role_code"] == "ACCUSED")

        civil = self._new_topology(
            "ignored", "CIVIL", "Synthetic civil damages",
            [
                {"entity": {"mode": "EXISTING", "entity_id": beta}, "role_code": "PLAINTIFF", "role_label": "plaintiff"},
                {"entity": {"mode": "EXISTING", "entity_id": alpha}, "role_code": "DEFENDANT", "role_label": "defendant"},
            ], matter_id=r1["matter_id"],
            relations=[{"relation_type": "SAME_UNDERLYING_FACTS", "target_proceeding_id": r1["proceeding_id"], "reason": "Same synthetic facts."}],
            numbers=["SYN-CIV-001"],
        )
        r2 = self._commit("civil.txt", "CIVIL CASE", civil, "PETITION")
        self.assertEqual(r1["matter_id"], r2["matter_id"])
        matter = self.archive.matter_get(r1["matter_id"])["matter"]
        p2 = matter["proceedings"][r2["proceeding_id"]]
        self.assertEqual({x["entity_id"] for x in p1["participants"]}, {x["entity_id"] for x in p2["participants"]})
        self.assertNotEqual({x["role_code"] for x in p1["participants"]}, {x["role_code"] for x in p2["participants"]})
        self.assertTrue(self.archive.matter_verify(r1["matter_id"])["ok"])

    def test_judge_discipline_is_separate_related_proceeding_with_judgment_trigger(self):
        criminal = self._new_topology(
            "JUDGMENT REVIEW MATTER", "CRIMINAL", "Origin criminal proceeding",
            [{"entity": self._new_entity("CLIENT PERSON"), "role_code": "COMPLAINANT", "role_label": "complainant"}],
        )
        origin = self._commit("origin.txt", "ORIGIN CASE", criminal, "COURT_JUDGMENT")
        matter = self.archive.matter_get(origin["matter_id"])["matter"]
        origin_p = matter["proceedings"][origin["proceeding_id"]]
        client_id = origin_p["participants"][0]["entity_id"]
        origin_case = self.archive.get(origin["case_id"])["case"]
        judgment = origin_case["documents"][0]

        discipline = self._new_topology(
            "ignored", "JUDGE_DISCIPLINE", "Synthetic judge discipline complaint",
            [
                {"entity": {"mode": "EXISTING", "entity_id": client_id}, "role_code": "DISCIPLINARY_COMPLAINANT", "role_label": "disciplinary complainant"},
                {"entity": self._new_entity("SYNTHETIC JUDGE"), "role_code": "SUBJECT_JUDGE", "role_label": "subject judge"},
            ], matter_id=origin["matter_id"],
            relations=[{"relation_type": "DISCIPLINARY_COMPLAINT_FROM", "target_proceeding_id": origin["proceeding_id"], "reason": "Complaint arises from the synthetic judgment."}],
            refs=[{"case_id": origin["case_id"], "document_id": judgment["document_id"], "reason": "Trigger judgment."}],
        )
        rd = self._commit("discipline.txt", "DISCIPLINE CASE", discipline, "PETITION")
        matter = self.archive.matter_get(origin["matter_id"])["matter"]
        dp = matter["proceedings"][rd["proceeding_id"]]
        self.assertEqual(dp["proceeding_type"], "JUDGE_DISCIPLINE")
        self.assertEqual(dp["relations"][0]["relation_type"], "DISCIPLINARY_COMPLAINT_FROM")
        self.assertEqual(dp["trigger_document_refs"][0]["case_id"], origin["case_id"])
        self.assertEqual(dp["trigger_document_refs"][0]["document_id"], judgment["document_id"])
        self.assertEqual(dp["trigger_document_refs"][0]["sha256"], judgment["sha256"])
        self.assertTrue(self.archive.matter_verify(origin["matter_id"])["ok"])
        md = self.archive.matter_get(origin["matter_id"])["matter_md"]
        self.assertIn("JUDGE_DISCIPLINE", md)
        self.assertIn("DISCIPLINARY_COMPLAINT_FROM", md)

    def test_search_finds_matter_by_entity_and_external_case_number(self):
        topology = self._new_topology(
            "SEARCHABLE MATTER", "CRIMINAL", "Searchable proceeding",
            [{"entity": self._new_entity("SEARCH PERSON"), "role_code": "COMPLAINANT", "role_label": "complainant"}],
            numbers=["SYN-998877"],
        )
        r = self._commit("search.txt", "SEARCH CASE", topology)
        self.assertEqual(self.archive.matter_search("SEARCH PERSON")[0]["matter_id"], r["matter_id"])
        self.assertEqual(self.archive.matter_search("SYN-998877")[0]["matter_id"], r["matter_id"])
        self.assertTrue(self.archive.entity_search("SEARCH PERSON"))

    def test_cross_matter_trigger_reference_is_rejected_without_orphan_mutation(self):
        t1 = self._new_topology(
            "MATTER ONE", "CRIMINAL", "Origin one",
            [{"entity": self._new_entity("ONE PERSON"), "role_code": "COMPLAINANT", "role_label": "complainant"}],
        )
        r1 = self._commit("one.txt", "CASE ONE", t1, "COURT_JUDGMENT")
        c1 = self.archive.get(r1["case_id"])["case"]
        d1 = c1["documents"][0]
        t2 = self._new_topology(
            "MATTER TWO", "CIVIL", "Origin two",
            [{"entity": self._new_entity("TWO PERSON"), "role_code": "PLAINTIFF", "role_label": "plaintiff"}],
        )
        r2 = self._commit("two.txt", "CASE TWO", t2)
        before_matter = self.archive.matter_get(r2["matter_id"])["matter"]
        before_entities = json.loads(self.archive._matter_store.entity_path.read_text(encoding="utf-8"))
        before_case_count = self.archive.rebuild_index()["case_count"]
        before_receipts = len(json.loads(self.archive.ingest_receipts_path.read_text(encoding="utf-8"))["receipts"])

        bad = self._new_topology(
            "ignored", "JUDGE_DISCIPLINE", "Bad cross matter",
            [{"entity": self._new_entity("BAD JUDGE"), "role_code": "SUBJECT_JUDGE", "role_label": "subject judge"}],
            matter_id=r2["matter_id"],
            refs=[{"case_id": r1["case_id"], "document_id": d1["document_id"], "reason": "forbidden cross matter"}],
        )
        snap = self._snapshot("bad.txt")
        decision = self._decision("bad.txt", snap, "BAD CASE", bad)
        with self.assertRaisesRegex(ValueError, "TOPOLOGY_TRIGGER_DOCUMENT_CROSS_MATTER_FORBIDDEN"):
            self.archive.commit_ingest(decision)
        after_matter = self.archive.matter_get(r2["matter_id"])["matter"]
        after_entities = json.loads(self.archive._matter_store.entity_path.read_text(encoding="utf-8"))
        self.assertEqual(before_matter, after_matter)
        self.assertEqual(before_entities, after_entities)
        self.assertEqual(before_case_count, self.archive.rebuild_index()["case_count"])
        after_receipts = len(json.loads(self.archive.ingest_receipts_path.read_text(encoding="utf-8"))["receipts"])
        self.assertEqual(before_receipts, after_receipts)
        self.assertTrue((self.archive.inbox_root / "bad.txt").is_file())
        orphan_docs = list(self.archive.root.rglob("DOC-*__bad.txt"))
        self.assertEqual(orphan_docs, [])

    def test_case_cannot_be_rebound_to_another_proceeding(self):
        first = self._new_topology(
            "REBIND MATTER", "CRIMINAL", "First proceeding",
            [{"entity": self._new_entity("REBIND PERSON"), "role_code": "COMPLAINANT", "role_label": "complainant"}],
        )
        r = self._commit("rebind.txt", "REBIND CASE", first)
        other = self._new_topology(
            "ignored", "CIVIL", "Other proceeding",
            [{"entity": self._new_entity("OTHER PERSON"), "role_code": "PLAINTIFF", "role_label": "plaintiff"}],
            matter_id=r["matter_id"],
        )
        with self.assertRaisesRegex(ValueError, "TOPOLOGY_CASE_ALREADY_BOUND_TO_OTHER_PROCEEDING"):
            self.archive.topology_bind_case(r["case_id"], other)

    def test_relation_target_must_be_in_same_matter(self):
        first = self._new_topology(
            "RELATION MATTER", "CRIMINAL", "First",
            [{"entity": self._new_entity("REL PERSON"), "role_code": "COMPLAINANT", "role_label": "complainant"}],
        )
        r = self._commit("rel1.txt", "REL ONE", first)
        bad = self._new_topology(
            "ignored", "APPEAL", "Bad appeal",
            [{"entity": self._new_entity("APPELLANT PERSON"), "role_code": "APPELLANT", "role_label": "appellant"}],
            matter_id=r["matter_id"],
            relations=[{"relation_type": "APPEAL_OF", "target_proceeding_id": "PR-20990101-AAAAAAAA", "reason": "unknown target"}],
        )
        snap = self._snapshot("relbad.txt")
        with self.assertRaisesRegex(ValueError, "TOPOLOGY_RELATION_TARGET_NOT_IN_MATTER"):
            self.archive.commit_ingest(self._decision("relbad.txt", snap, "REL BAD", bad))
        self.assertTrue((self.archive.inbox_root / "relbad.txt").is_file())

    def test_verify_detects_illegal_global_entity_role(self):
        topology = self._new_topology(
            "GLOBAL ROLE MATTER", "CIVIL", "Civil",
            [{"entity": self._new_entity("GLOBAL PERSON"), "role_code": "PLAINTIFF", "role_label": "plaintiff"}],
        )
        r = self._commit("global.txt", "GLOBAL CASE", topology)
        store = json.loads(self.archive._matter_store.entity_path.read_text(encoding="utf-8"))
        store["entities"][0]["role_code"] = "PLAINTIFF"
        self.archive._matter_store.entity_path.write_text(json.dumps(store), encoding="utf-8")
        v = self.archive.matter_verify(r["matter_id"])
        self.assertFalse(v["ok"])
        self.assertTrue(any(x.startswith("ENTITY_GLOBAL_ROLE_FORBIDDEN") for x in v["errors"]))

    def test_active_ingest_requires_topology_and_noncase_forbids_it(self):
        snap = self._snapshot("required.txt")
        topology = self._new_topology(
            "REQUIRED MATTER", "CIVIL", "Required",
            [{"entity": self._new_entity("REQ PERSON"), "role_code": "PLAINTIFF", "role_label": "plaintiff"}],
        )
        decision = self._decision("required.txt", snap, "REQUIRED CASE", topology)
        decision.pop("topology")
        with self.assertRaisesRegex(ValueError, "INGEST_TOPOLOGY_BINDING_REQUIRED"):
            self.archive.commit_ingest(decision)

        snap2 = self._snapshot("noncase.txt")
        noncase = {
            "protocol": INGEST_PROTOCOL, "source_relative_path": "noncase.txt",
            "snapshot_id": snap2["snapshot_id"], "snapshot_sha256": snap2["snapshot_sha256"],
            "disposition": "NOT_RELEVANT", "reason": "not a case", "statements": [], "topology": topology,
        }
        with self.assertRaisesRegex(ValueError, "INGEST_NONCASE_TOPOLOGY_FORBIDDEN"):
            self.archive.commit_ingest(noncase)


if __name__ == "__main__":
    unittest.main()
