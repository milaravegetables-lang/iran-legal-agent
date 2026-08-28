from __future__ import annotations
import tempfile, unittest
from pathlib import Path
from iran_legal_agent.models import CaseCreateRequest, RecordType
from iran_legal_agent.repository import CaseRepository
from iran_legal_reconciliation.position_kernel import PositionKernel, PositionRequest

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT.parent / "runtime"

class PositionKernelTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = CaseRepository(Path(self.tmp.name)/"test.sqlite3", RUNTIME/"migrations")
        self.repo.migrate()
        self.case = self.repo.create_case(CaseCreateRequest(title="kernel test", metadata={}, provenance={"source":"test"}, idempotency_key="case-alpha"))
        self.other = self.repo.create_case(CaseCreateRequest(title="other", metadata={}, provenance={"source":"test"}, idempotency_key="case-beta"))
        self.kernel = PositionKernel(self.repo)
        self.auth = self._record(self.case.case_id, RecordType.AUTHORITY, {"title":"human supplied rule"}, "VERIFIED")
        self.fact1 = self._record(self.case.case_id, RecordType.FACT, {"fact":"delivery occurred"}, "VERIFIED")
        self.fact2 = self._record(self.case.case_id, RecordType.FACT, {"fact":"payment absent"}, "VERIFIED")
        self.ev1 = self._record(self.case.case_id, RecordType.EVIDENCE, {"description":"receipt"}, "VERIFIED")
        self.ev2 = self._record(self.case.case_id, RecordType.EVIDENCE, {"description":"ledger"}, "VERIFIED")

    def tearDown(self): self.tmp.cleanup()

    def _record(self, case_id, rtype, payload, status):
        return self.repo.create_record(case_id, rtype, payload, {"source":"test"}, status=status)

    def _payload(self):
        return {"rule_statement":"claim requires E1 and E2", "rule_origin":"HUMAN_SUPPLIED", "authority_refs":[self.auth.record_id], "currentness_required":False, "elements":[
            {"element_id":"E1","requirement":"delivery","burden_owner":"CLAIMANT","fact_refs":[self.fact1.record_id],"evidence_refs":[self.ev1.record_id]},
            {"element_id":"E2","requirement":"non-payment","burden_owner":"CLAIMANT","fact_refs":[self.fact2.record_id],"evidence_refs":[self.ev2.record_id]}]}

    def assess(self, payload=None):
        p = payload or self._payload()
        return self.kernel.assess(PositionRequest.from_payload(self.case.case_id,p))

    def test_supported_requires_all_elements(self):
        result=self.assess(); self.assertEqual(result.status.value,"SUPPORTED")
        self.assertTrue(all(e.burden_status.value=="SATISFIED" for e in result.elements))
        self.assertTrue(result.run_id); self.assertTrue(result.audit_correlation_id)

    def test_missing_evidence_cannot_support_position(self):
        p=self._payload(); p["elements"][1]["evidence_refs"]=[]
        result=self.assess(p); self.assertEqual(result.status.value,"PARTIALLY_SUPPORTED")
        self.assertEqual(result.elements[1].status.value,"MISSING")

    def test_unresolved_contradiction_only_disputes(self):
        p=self._payload(); p["contradictions"]=[{"contradiction_id":"C1","left_ref":self.fact1.record_id,"right_ref":self.ev1.record_id,"contested_element_ids":["E1"],"resolved":False}]
        result=self.assess(p); self.assertEqual(result.status.value,"PARTIALLY_SUPPORTED")
        self.assertEqual(result.elements[0].status.value,"DISPUTED")
        self.assertIn("proves no falsity",result.elements[0].disputes[0]["message"])

    def test_supported_counterposition_disputes_element(self):
        p=self._payload(); p["counterpositions"]=[{"counterposition_id":"CP1","statement":"payment may have occurred","contested_element_ids":["E2"],"evidence_refs":[self.ev1.record_id]}]
        result=self.assess(p); self.assertEqual(result.counterpositions[0]["status"],"SUPPORTED")
        self.assertEqual(result.elements[1].status.value,"DISPUTED")

    def test_cross_case_reference_fails_closed(self):
        foreign=self._record(self.other.case_id,RecordType.EVIDENCE,{"description":"foreign"},"VERIFIED")
        p=self._payload(); p["elements"][0]["evidence_refs"]=[foreign.record_id]
        result=self.assess(p); self.assertEqual(result.status.value,"BLOCKED")
        self.assertEqual(result.elements[0].status.value,"BLOCKED")

    def test_caller_cannot_inject_computed_status(self):
        p=self._payload(); p["elements"][0]["status"]="SUPPORTED"
        with self.assertRaises(ValueError): PositionRequest.from_payload(self.case.case_id,p)

    def test_inference_only_never_satisfies_element_burden(self):
        run_id=self.repo.create_run(self.case.case_id,"test",{})
        self.repo.update_run(run_id,self.case.case_id,"COMPLETED",{"policy_decision":"ALLOW","label":"INFERENCE"})
        p=self._payload(); p["elements"][0]["fact_refs"]=[]; p["elements"][0]["evidence_refs"]=[]; p["elements"][0]["inference_run_ids"]=[run_id]
        result=self.assess(p); self.assertEqual(result.elements[0].status.value,"MISSING")
        self.assertNotEqual(result.status.value,"SUPPORTED")

    def test_currentness_requires_official_verification_bundle(self):
        p=self._payload(); p["currentness_required"]=True
        result=self.assess(p); self.assertEqual(result.status.value,"BLOCKED")
        self.assertTrue(any(b["code"]=="CURRENTNESS_VERIFICATION_REQUIRED" for b in result.blockers))

    def test_empty_rule_blocks(self):
        p=self._payload(); p["rule_statement"]=""
        result=self.assess(p); self.assertEqual(result.status.value,"BLOCKED")

    def test_no_elements_blocks(self):
        p=self._payload(); p["elements"]=[]
        result=self.assess(p); self.assertEqual(result.status.value,"BLOCKED")

    def test_runtime_entry_exposes_bounded_position_assess(self):
        from iran_legal_reconciliation.runtime_entry import RuntimeEntry
        with tempfile.TemporaryDirectory() as td:
            entry=RuntimeEntry(Path(td))
            created=entry.handle({"operation":"case_create","payload":{"title":"entry kernel"}})
            self.assertTrue(created["ok"])
            cid=created["case_id"]
            repo=entry.service.repository
            auth=repo.create_record(cid,RecordType.AUTHORITY,{"title":"rule"},{"source":"test"},status="VERIFIED")
            fact=repo.create_record(cid,RecordType.FACT,{"fact":"x"},{"source":"test"},status="VERIFIED")
            ev=repo.create_record(cid,RecordType.EVIDENCE,{"description":"x"},{"source":"test"},status="VERIFIED")
            response=entry.handle({"operation":"position_assess","payload":{"case_id":cid,"rule_statement":"rule","rule_origin":"HUMAN_SUPPLIED","authority_refs":[auth.record_id],"currentness_required":False,"elements":[{"element_id":"E1","requirement":"x","fact_refs":[fact.record_id],"evidence_refs":[ev.record_id]}]}})
            self.assertTrue(response["ok"])
            self.assertEqual(response["position"]["position_status"],"SUPPORTED")
            self.assertTrue(response["deterministic_kernel"])
            self.assertFalse(response["model_provider_used"])

if __name__ == "__main__": unittest.main()
