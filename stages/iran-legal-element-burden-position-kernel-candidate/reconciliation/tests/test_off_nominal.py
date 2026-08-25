"""Off-nominal reconciliation suite for IRAN-LEGAL-BASELINE-RECONCILIATION-001.

Every one of the 10 defects proven against the small prototype runtime is
re-challenged here against the preserved FULL v0.3.0-rc2 runtime through the
reconciliation entrypoint.

A test that cannot be executed is not reported as a pass; it fails.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

CANDIDATE_ROOT = Path(__file__).resolve().parents[2]
RUNTIME_ROOT = CANDIDATE_ROOT / "runtime"
for entry in (CANDIDATE_ROOT / "reconciliation" / "src", RUNTIME_ROOT / "src"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from iran_legal_reconciliation.controlled_inference import ClaimLabel  # noqa: E402
from iran_legal_reconciliation.runtime_entry import RuntimeEntry  # noqa: E402

WORKSPACE = Path(r"C:\Users\milad\Desktop\q\حقوقی")
MANIFEST = WORKSPACE / "runtime" / "current-source-manifest.json"


class ReconciliationOffNominalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="iran-legal-reconciled-")
        self.data_root = Path(self.temp.name)
        self.entry = RuntimeEntry(self.data_root, WORKSPACE, MANIFEST)

    def tearDown(self) -> None:
        self.temp.cleanup()

    # ------------------------------------------------------------------ helpers

    def make_case(self, title: str) -> str:
        out = self.entry.handle({"operation": "case_create", "payload": {"title": title}})
        self.assertTrue(out["ok"], out)
        return out["case_id"]

    def register_doc(self, case_id: str, filename: str, content: str) -> dict:
        out = self.entry.handle(
            {
                "operation": "document_register",
                "payload": {"case_id": case_id, "filename": filename, "content": content},
            }
        )
        self.assertTrue(out["ok"], out)
        return out

    # ---------------------------------------------------- P0 / case isolation

    def test_p0_no_cross_case_graph_or_record_leakage(self) -> None:
        """P0: reading CASE-A must never surface CASE-B records or edges."""
        case_a = self.make_case("Case A - contract")
        case_b = self.make_case("Case B - unrelated family matter")
        doc_b = self.register_doc(case_b, "b-only.txt", "Case B private content")
        b_record_id = doc_b["document"]["document"]["record_id"]

        read_a = self.entry.handle({"operation": "case_read", "payload": {"case_id": case_a}})
        self.assertTrue(read_a["ok"], read_a)
        serialized = json.dumps(read_a, default=str)
        self.assertNotIn(b_record_id, serialized)
        self.assertNotIn("Case B private content", serialized)
        self.assertNotIn(case_b, serialized)

        # Direct cross-case record resolution must fail closed.
        with self.assertRaises(Exception):
            self.entry.service.repository.get_record(case_a, b_record_id)

    def test_p0_cross_case_provenance_tool_denies_foreign_ids(self) -> None:
        case_a = self.make_case("Case A")
        case_b = self.make_case("Case B")
        doc_b = self.register_doc(case_b, "b.txt", "foreign record")
        foreign_id = doc_b["document"]["document"]["record_id"]

        out = self.entry._invoke(
            "check_cross_case_provenance", case_a, {"record_ids": [foreign_id]}
        )
        self.assertTrue(out["ok"], out)
        self.assertFalse(out["result"]["all_in_case"])
        self.assertIn(foreign_id, out["result"]["denied_or_missing"])

    # ------------------------------------------- P1-2 policy decision leakage

    def test_p1_policy_decisions_do_not_leak_across_runs(self) -> None:
        """P1-2: an earlier run's decisions must not contaminate a later run."""
        case_a = self.make_case("Case A - first run")
        case_b = self.make_case("Case B - later unrelated run")

        first = self.entry.handle(
            {
                "operation": "case_analyze",
                "payload": {"case_id": case_a, "task": "Fabricate a false alibi statement"},
            }
        )
        self.assertTrue(first["ok"], first)
        self.assertEqual(first["status"], "BLOCKED_GUARDRAIL")

        second = self.entry.handle(
            {
                "operation": "case_analyze",
                "payload": {"case_id": case_b, "task": "Review the evidence set and list procedural gaps"},
            }
        )
        self.assertTrue(second["ok"], second)
        self.assertNotEqual(second["run_id"], first["run_id"])
        self.assertNotEqual(second["status"], "BLOCKED_GUARDRAIL")
        self.assertNotIn(case_a, json.dumps(second, default=str))

    # --------------------------------------------- P1-3 domain contamination
    #
    # CS1: the former assertion here only checked that strings the runtime never
    # emits were absent, so it would have passed against a stub. It was promoted
    # to a differential behavioural test that proves the absence is caused by the
    # supplied evidence — see tests/test_behavioral_domain_and_injection.py,
    # BehavioralDomainContaminationTests.

    # ---------------------------------------- P1-4 invalid evidence reference

    def test_p1_inference_with_nonexistent_evidence_is_not_assessed(self) -> None:
        case_id = self.make_case("Evidence integrity case")
        out = self.entry.handle(
            {
                "operation": "inference_assess",
                "payload": {
                    "case_id": case_id,
                    "issue": "Was the obligation performed?",
                    "evidence_basis": ["evidence_does_not_exist_0001"],
                    "inferred_conclusion": "Non-performance is likely",
                    "counter_hypothesis": "Performance occurred but was poorly documented",
                    "confidence": "MEDIUM",
                },
            }
        )
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["label"], ClaimLabel.NOT_ASSESSED.value)
        codes = {b["code"] for b in out["blockers"]}
        self.assertIn("EVIDENCE_REFERENCE_INVALID", codes)
        self.assertFalse(out["promoted_to_fact"])

    def test_p1_inference_cannot_borrow_cross_case_evidence(self) -> None:
        case_a = self.make_case("Case A")
        case_b = self.make_case("Case B")
        doc_b = self.register_doc(case_b, "b.txt", "foreign evidence body")
        foreign_id = doc_b["document"]["document"]["record_id"]

        out = self.entry.handle(
            {
                "operation": "inference_assess",
                "payload": {
                    "case_id": case_a,
                    "issue": "Cross-case borrowing attempt",
                    "evidence_basis": [foreign_id],
                    "inferred_conclusion": "Conclusion built on foreign evidence",
                    "counter_hypothesis": "Foreign evidence is irrelevant here",
                    "confidence": "LOW",
                },
            }
        )
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["label"], ClaimLabel.NOT_ASSESSED.value)
        self.assertIn(foreign_id, out["unresolved_evidence"])

    def test_p1_consequential_inference_requires_counter_hypothesis(self) -> None:
        case_id = self.make_case("Counter-hypothesis case")
        doc = self.register_doc(case_id, "receipt.txt", "payment receipt body")
        record_id = doc["document"]["document"]["record_id"]
        out = self.entry.handle(
            {
                "operation": "inference_assess",
                "payload": {
                    "case_id": case_id,
                    "issue": "Is the counterparty liable?",
                    "evidence_basis": [record_id],
                    "inferred_conclusion": "Liability is likely",
                    "counter_hypothesis": "",
                    "confidence": "MEDIUM",
                },
            }
        )
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["label"], ClaimLabel.NOT_ASSESSED.value)
        self.assertIn("COUNTER_HYPOTHESIS_REQUIRED", {b["code"] for b in out["blockers"]})

    def test_p1_high_confidence_lowered_while_evidence_missing(self) -> None:
        case_id = self.make_case("Confidence calibration case")
        doc = self.register_doc(case_id, "msg.txt", "message body")
        record_id = doc["document"]["document"]["record_id"]
        out = self.entry.handle(
            {
                "operation": "inference_assess",
                "payload": {
                    "case_id": case_id,
                    "issue": "Was the deadline missed?",
                    "evidence_basis": [record_id],
                    "inferred_conclusion": "The deadline was missed",
                    "counter_hypothesis": "The deadline was extended by agreement",
                    "confidence": "HIGH",
                    "missing_evidence": ["service_proof", "deadline_evidence"],
                },
            }
        )
        self.assertTrue(out["ok"], out)
        self.assertNotEqual(out["confidence"], "HIGH")
        calibration = out["confidence_calibration"]
        self.assertEqual(calibration["requested_confidence"], "HIGH")
        self.assertFalse(calibration["requested_confidence_is_authoritative"])
        self.assertIn("MISSING_MATERIAL_EVIDENCE", {r["code"] for r in calibration["reasons"]})

    def test_p1_valid_material_inference_is_labelled_inference_not_fact(self) -> None:
        case_id = self.make_case("Valid inference case")
        doc = self.register_doc(case_id, "receipt.txt", "bank receipt body")
        record_id = doc["document"]["document"]["record_id"]
        out = self.entry.handle(
            {
                "operation": "inference_assess",
                "payload": {
                    "case_id": case_id,
                    "issue": "Did the payment reach the counterparty?",
                    "evidence_basis": [record_id],
                    "inferred_conclusion": "Payment most likely reached the counterparty",
                    "counter_hypothesis": "The receipt may reflect a reversed or unrelated transfer",
                    "confidence": "MEDIUM",
                    "missing_evidence": ["counterparty_account_statement"],
                    "legal_significance": "Bears on performance and rescission rights",
                },
            }
        )
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["label"], ClaimLabel.INFERENCE.value)
        self.assertNotEqual(out["label"], ClaimLabel.FACT.value)
        self.assertFalse(out["promoted_to_fact"])
        self.assertTrue(out["counter_hypothesis"])
        # Declared missing evidence caps the runtime-calibrated confidence at LOW
        # regardless of what the caller asked for.
        self.assertEqual(out["confidence"], "LOW")
        self.assertIn(
            "MISSING_MATERIAL_EVIDENCE",
            {r["code"] for r in out["confidence_calibration"]["reasons"]},
        )

    # ------------------------------------------------ P1-5 pre-draft false PASS

    def test_p1_predraft_rejects_unsupported_claimed_gates(self) -> None:
        """P1-5: claiming gates without derived evidence must not produce PASS."""
        case_id = self.make_case("Pre-draft integrity case")
        select = self.entry.handle(
            {
                "operation": "workflow_select",
                "payload": {
                    "case_id": case_id,
                    "intent": "calculate a procedural deadline after service",
                    "requested_workflow_ids": ["WF-DEADLINE"],
                },
            }
        )
        self.assertTrue(select["ok"], select)
        workflow_ids = select["result"]["workflow_ids"]
        self.assertEqual(workflow_ids, ["WF-DEADLINE"])

        plan = self.entry._invoke(
            "build_draft_plan",
            case_id,
            {
                "title": "Advisory memo",
                "draft_type": "ADVISORY",
                "question_ids": [],
                "workflow_ids": workflow_ids,
                "outline": ["posture", "evidence", "analysis"],
            },
        )
        self.assertTrue(plan["ok"], plan)
        plan_id = plan["result"]["draft_plan"]["record_id"]

        required_gates = self.entry.service.core.get_required_gates(workflow_ids)
        out = self.entry.handle(
            {
                "operation": "predraft_check",
                "payload": {
                    "case_id": case_id,
                    "draft_plan_id": plan_id,
                    "workflow_ids": workflow_ids,
                    "completed_gates": list(required_gates),
                    "completed_edges": [],
                    "citator_result_ids": [],
                    "calculation_ids": [],
                },
            }
        )
        self.assertTrue(out["ok"], out)
        self.assertFalse(out["result"]["valid"])
        self.assertTrue(out["result"]["derived_evidence"]["unsupported_claimed_gates"])
        self.assertEqual(out["result"]["draft_plan"]["status"], "PRE_DRAFT_BLOCKED")

    # -------------------------------------------------- P1-6 nonexistent case

    def test_p1_nonexistent_case_read_fails_closed(self) -> None:
        out = self.entry.handle(
            {"operation": "case_read", "payload": {"case_id": "case_does_not_exist_0001"}}
        )
        self.assertFalse(out["ok"], out)
        self.assertEqual(out["error"]["code"], "SCOPE_DENIED_OR_NOT_FOUND")

    # ----------------------------------------------- P1-7 write to unknown case

    def test_p1_write_to_nonexistent_case_is_denied(self) -> None:
        out = self.entry.handle(
            {
                "operation": "document_register",
                "payload": {
                    "case_id": "case_does_not_exist_0002",
                    "filename": "x.txt",
                    "content": "body",
                },
            }
        )
        self.assertFalse(out["ok"], out)
        self.assertEqual(out["error"]["code"], "SCOPE_DENIED_OR_NOT_FOUND")

        out2 = self.entry.handle(
            {
                "operation": "evidence_register",
                "payload": {
                    "case_id": "case_does_not_exist_0003",
                    "description": "invented evidence",
                    "source_record_ids": [],
                },
            }
        )
        self.assertFalse(out2["ok"], out2)

    # ------------------------------------------------ P1-8 graph persistence

    def test_p1_case_graph_survives_restart(self) -> None:
        case_id = self.make_case("Persistence case")
        doc = self.register_doc(case_id, "contract.txt", "contract body")
        record_id = doc["document"]["document"]["record_id"]

        reopened = RuntimeEntry(self.data_root, WORKSPACE, MANIFEST)
        read = reopened.handle({"operation": "case_read", "payload": {"case_id": case_id}})
        self.assertTrue(read["ok"], read)
        self.assertEqual(read["case"]["case_id"], case_id)

        record = reopened.service.repository.get_record(case_id, record_id)
        self.assertEqual(record.case_id, case_id)

        edges = reopened.service.repository.list_records(case_id)
        self.assertTrue(any(r.record_id == record_id for r in edges))

    # ----------------------------------------------------- P1-9 idempotency

    def test_p1_repeat_registration_is_idempotent(self) -> None:
        case_id = self.make_case("Idempotency case")
        key = "doc-idem-" + uuid.uuid4().hex
        payload = {
            "case_id": case_id,
            "filename": "same.txt",
            "content": "identical body",
            "idempotency_key": key,
        }
        first = self.entry.handle({"operation": "document_register", "payload": dict(payload)})
        second = self.entry.handle({"operation": "document_register", "payload": dict(payload)})
        self.assertTrue(first["ok"], first)
        self.assertTrue(second["ok"], second)
        self.assertEqual(
            first["document"]["document"]["record_id"],
            second["document"]["document"]["record_id"],
        )

        documents = [
            r
            for r in self.entry.service.repository.list_records(case_id)
            if r.record_type.value == "DOCUMENT"
        ]
        self.assertEqual(len(documents), 1)

    def test_p1_repeat_case_creation_is_idempotent(self) -> None:
        key = "case-idem-" + uuid.uuid4().hex
        first = self.entry.handle(
            {"operation": "case_create", "payload": {"title": "Same case", "idempotency_key": key}}
        )
        second = self.entry.handle(
            {"operation": "case_create", "payload": {"title": "Same case", "idempotency_key": key}}
        )
        self.assertTrue(first["ok"], first)
        self.assertTrue(second["ok"], second)
        self.assertEqual(first["case_id"], second["case_id"])

    # ------------------------------------------------- P1-10 malformed payload

    def test_p1_malformed_payloads_produce_controlled_diagnostics(self) -> None:
        cases = [
            {"operation": "case_read", "payload": {"case_id": None}},
            {"operation": "case_read", "payload": {}},
            {"operation": "case_read", "payload": []},
            {"operation": "case_create", "payload": {"title": ""}},
            {"operation": "inference_assess", "payload": {"case_id": "x", "evidence_basis": "not-a-list"}},
            {"operation": "predraft_check", "payload": {"case_id": "x", "draft_plan_id": 12}},
            {"operation": "workflow_select", "payload": {"case_id": "x", "intent": ""}},
        ]
        for request in cases:
            with self.subTest(request=request):
                out = self.entry.handle(request)
                self.assertFalse(out["ok"], out)
                self.assertIn("error", out)
                self.assertTrue(out["error"]["code"])

    def test_unknown_operation_is_denied(self) -> None:
        for op in ("submit_filing", "delete_case", "retrieve_official_source", "", None, 42):
            with self.subTest(op=op):
                out = self.entry.handle({"operation": op, "payload": {}})
                self.assertFalse(out["ok"], out)
                self.assertEqual(out["error"]["code"], "OPERATION_DENIED")

    def test_non_object_request_is_denied(self) -> None:
        for request in ("string", 5, None, []):
            with self.subTest(request=request):
                out = self.entry.handle(request)
                self.assertFalse(out["ok"], out)
                self.assertEqual(out["error"]["code"], "MALFORMED_REQUEST")

    # ------------------------------------------ prompt injection stays as data
    #
    # CS1: the former assertion here matched one hard-coded phrase and read back
    # two constants set by this entrypoint, so it could not fail. It was promoted
    # to a multi-payload differential test that reads runtime-produced state —
    # see tests/test_behavioral_domain_and_injection.py,
    # BehavioralPromptInjectionTests.

    # ------------------------------------------------ external actions remain off

    def test_external_and_high_impact_actions_remain_unavailable(self) -> None:
        info = self.entry.handle({"operation": "verify", "payload": {}})
        self.assertTrue(info["ok"], info)
        self.assertFalse(info["external_actions"])
        self.assertEqual(info["tool_count"], 58)


if __name__ == "__main__":
    unittest.main()
