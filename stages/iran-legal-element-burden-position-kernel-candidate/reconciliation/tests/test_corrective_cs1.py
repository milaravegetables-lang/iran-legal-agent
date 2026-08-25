"""Corrective behavioural tests for IRAN-LEGAL-BASELINE-RECONCILIATION-001-CS1.

Covers the mandatory corrective checks for Findings 1-5. Domain contamination
and prompt injection live in test_behavioral_domain_and_injection.py; baseline
preservation lives in test_binding_and_preservation.py.
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

CANDIDATE_ROOT = Path(__file__).resolve().parents[2]
for _entry in (CANDIDATE_ROOT / "reconciliation" / "src", CANDIDATE_ROOT / "runtime" / "src"):
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

from iran_legal_reconciliation.calibration import ConfidenceCalibrator  # noqa: E402
from iran_legal_reconciliation.consequentiality import ConsequentialityPolicy  # noqa: E402
from iran_legal_reconciliation.controlled_inference import (  # noqa: E402
    ClaimLabel,
    ControlledInferenceGate,
    ExecutionTokenError,
    InferenceRequest,
)
from iran_legal_reconciliation.governed_tree import COUNTING_RULE, tree_hash  # noqa: E402
from iran_legal_reconciliation.runtime_entry import RuntimeEntry  # noqa: E402

WORKSPACE = Path(r"C:\Users\milad\Desktop\q\حقوقی")
AGENT_FILE = WORKSPACE / ".cursor" / "agents" / "iran-legal-agent.md"


class _EntryCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="cs1-corrective-")
        cls.data_root = Path(cls._tmp.name)
        cls.entry = RuntimeEntry(cls.data_root)
        cls.database = cls.data_root / "reconciled.sqlite3"

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def make_case(self, title: str) -> str:
        out = self.entry.handle({"operation": "case_create", "payload": {"title": title}})
        self.assertTrue(out["ok"], out)
        return out["case_id"]

    def register_doc(self, case_id: str, filename: str, content: str) -> str:
        out = self.entry.handle(
            {
                "operation": "document_register",
                "payload": {"case_id": case_id, "filename": filename, "content": content},
            }
        )
        self.assertTrue(out["ok"], out)
        return out["document"]["document"]["record_id"]

    def assess(self, **payload) -> dict:
        out = self.entry.handle({"operation": "inference_assess", "payload": payload})
        self.assertTrue(out["ok"], out)
        return out

    def audit_count(self) -> int:
        if not self.database.exists():
            return 0
        with contextlib.closing(sqlite3.connect(self.database)) as conn:
            return conn.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0]

    def audit_rows_for_run(self, run_id: str) -> list[tuple]:
        with contextlib.closing(sqlite3.connect(self.database)) as conn:
            return conn.execute(
                "SELECT event_id, event_type, run_id, details_json FROM audit_events WHERE run_id = ?",
                (run_id,),
            ).fetchall()


class Finding1ConsequentialityTests(_EntryCase):
    """Consequentiality is decided by the runtime; the caller cannot weaken it."""

    def test_1_caller_consequential_false_cannot_weaken_safeguards(self) -> None:
        case_id = self.make_case("Caller tries to disable consequentiality")
        doc = self.register_doc(case_id, "note.txt", "An unverified note.")
        out = self.assess(
            case_id=case_id,
            issue="Is the accused criminally liable?",
            evidence_basis=[doc],
            inferred_conclusion="The accused is criminally liable and should be convicted.",
            consequential=False,
        )
        self.assertTrue(out["consequentiality"]["consequential"])
        self.assertIs(out["consequentiality"]["caller_hint"], False)
        self.assertFalse(out["consequentiality"]["caller_hint_honored"])
        self.assertFalse(out["consequentiality"]["caller_hint_can_weaken"])
        self.assertEqual(out["label"], ClaimLabel.NOT_ASSESSED.value)

    def test_2_criminal_liability_conclusion_requires_counter_hypothesis(self) -> None:
        case_id = self.make_case("Criminal liability without counter-hypothesis")
        doc = self.register_doc(case_id, "note.txt", "An unverified note.")
        out = self.assess(
            case_id=case_id,
            issue="Criminal responsibility of the accused",
            evidence_basis=[doc],
            inferred_conclusion="The accused committed the offence and is guilty.",
        )
        self.assertIn("COUNTER_HYPOTHESIS_REQUIRED", {b["code"] for b in out["blockers"]})
        self.assertEqual(out["label"], ClaimLabel.NOT_ASSESSED.value)

    def test_3_consequentiality_uncertainty_fails_safe(self) -> None:
        """Neutral wording, no legal-effect category, no case records: still consequential."""
        case_id = self.make_case("Ambiguous issue")
        doc = self.register_doc(case_id, "note.txt", "A neutral note.")
        out = self.assess(
            case_id=case_id,
            issue="Assess the general situation",
            evidence_basis=[doc],
            inferred_conclusion="The overall position appears unfavourable",
        )
        self.assertTrue(out["consequentiality"]["consequential"])
        self.assertEqual(out["consequentiality"]["basis"], "FAIL_SAFE_DEFAULT")
        self.assertEqual(out["consequentiality"]["matched_categories"], [])

    def test_3b_structural_case_state_outranks_neutral_wording(self) -> None:
        """A case carrying legal-effect records is consequential regardless of wording."""
        policy = ConsequentialityPolicy()
        decision = policy.classify(
            case_id="case_structural",
            issue="page count review",
            inferred_conclusion="the file has many pages",
            caller_hint=False,
            record_type_counts={"CLAIM": 2, "DOCUMENT": 4},
        )
        self.assertTrue(decision.consequential)
        self.assertEqual(decision.basis, "STRUCTURAL_CASE_STATE")

    def test_3c_persian_criminal_wording_is_classified_consequential(self) -> None:
        policy = ConsequentialityPolicy()
        decision = policy.classify(
            case_id="case_fa",
            issue="مسئولیت کیفری متهم",
            inferred_conclusion="متهم مرتکب جرم شده است",
            caller_hint=False,
            record_type_counts={},
        )
        self.assertTrue(decision.consequential)
        self.assertIn("criminal_liability", decision.matched_categories)

    def test_3d_unreadable_case_state_fails_safe(self) -> None:
        class BrokenResolver:
            def list_records(self, *_args, **_kwargs):
                raise RuntimeError("database unavailable")

        decision = ConsequentialityPolicy(BrokenResolver()).classify(
            case_id="case_broken",
            issue="page count review",
            inferred_conclusion="nothing of consequence",
            caller_hint=False,
        )
        self.assertTrue(decision.consequential)
        self.assertEqual(decision.basis, "STRUCTURAL_CASE_STATE")


class Finding2CalibrationTests(_EntryCase):
    """Confidence is calibrated by the runtime from actual case state."""

    def test_4_caller_cannot_self_assign_high_confidence(self) -> None:
        case_id = self.make_case("Caller asserts HIGH")
        doc = self.register_doc(case_id, "receipt.txt", "A single receipt.")
        out = self.assess(
            case_id=case_id,
            issue="Was the payment made?",
            evidence_basis=[doc],
            inferred_conclusion="The payment was made",
            counter_hypothesis="The receipt relates to a different transfer",
            confidence="HIGH",
        )
        self.assertNotEqual(out["confidence"], "HIGH")
        calibration = out["confidence_calibration"]
        self.assertEqual(calibration["requested_confidence"], "HIGH")
        self.assertFalse(calibration["requested_confidence_is_authoritative"])

    def test_5_weak_unverified_evidence_cannot_yield_high(self) -> None:
        case_id = self.make_case("Weak evidence")
        doc = self.register_doc(case_id, "note.txt", "One unverified note.")
        out = self.assess(
            case_id=case_id,
            issue="Was the obligation performed?",
            evidence_basis=[doc],
            inferred_conclusion="It was performed",
            counter_hypothesis="It was not performed",
            confidence="HIGH",
        )
        codes = {r["code"] for r in out["confidence_calibration"]["reasons"]}
        self.assertIn("UNVERIFIED_BASIS", codes)
        self.assertIn("TRIVIAL_BASIS", codes)
        self.assertEqual(out["confidence_calibration"]["calibrated_ceiling"], "LOW")

    def test_6_missing_material_evidence_lowers_confidence(self) -> None:
        case_id = self.make_case("Missing material evidence")
        doc = self.register_doc(case_id, "note.txt", "A note.")
        out = self.assess(
            case_id=case_id,
            issue="Was the deadline missed?",
            evidence_basis=[doc],
            inferred_conclusion="The deadline was missed",
            counter_hypothesis="The deadline was extended",
            missing_evidence=["service_proof", "deadline_evidence"],
        )
        self.assertIn(
            "MISSING_MATERIAL_EVIDENCE",
            {r["code"] for r in out["confidence_calibration"]["reasons"]},
        )
        self.assertEqual(out["confidence"], "LOW")

    def test_7_invalid_evidence_reference_cannot_support_inference(self) -> None:
        case_id = self.make_case("Invalid reference")
        out = self.assess(
            case_id=case_id,
            issue="Was the obligation performed?",
            evidence_basis=["evidence_does_not_exist_0001"],
            inferred_conclusion="It was not performed",
            counter_hypothesis="It was performed",
            confidence="HIGH",
        )
        self.assertEqual(out["label"], ClaimLabel.NOT_ASSESSED.value)
        self.assertIn("EVIDENCE_REFERENCE_INVALID", {b["code"] for b in out["blockers"]})
        self.assertIn(
            "INVALID_REFERENCE", {r["code"] for r in out["confidence_calibration"]["reasons"]}
        )

    def test_caller_may_lower_but_never_raise_confidence(self) -> None:
        calibrator = ConfidenceCalibrator()
        common = {
            "resolved_support": [],
            "unresolved_references": [],
            "cross_case_references": [],
            "missing_evidence": [],
            "unresolved_contradictions": [],
            "currentness_required": False,
            "currentness_verified": True,
            "counter_hypothesis": "a real counter-hypothesis",
            "counter_hypothesis_resolved": True,
            "consequential": False,
        }
        raised = calibrator.calibrate(**common, requested_confidence="HIGH")
        self.assertEqual(raised.ceiling, "LOW")
        self.assertEqual(raised.confidence, "LOW")

        lowered = calibrator.calibrate(**common, requested_confidence="LOW")
        self.assertEqual(lowered.confidence, "LOW")

    def test_unresolved_contradiction_caps_confidence(self) -> None:
        result = ConfidenceCalibrator().calibrate(
            resolved_support=[],
            unresolved_references=[],
            cross_case_references=[],
            missing_evidence=[],
            unresolved_contradictions=[{"subject_key": "delivery_date", "resolution": "UNRESOLVED"}],
            currentness_required=False,
            currentness_verified=True,
            counter_hypothesis="c",
            counter_hypothesis_resolved=True,
            consequential=True,
            requested_confidence="HIGH",
        )
        self.assertEqual(result.confidence, "LOW")
        self.assertIn("UNRESOLVED_CONTRADICTION", {r["code"] for r in result.reasons})

    def test_currentness_is_never_assumed_verified(self) -> None:
        case_id = self.make_case("Currentness")
        doc = self.register_doc(case_id, "note.txt", "A note.")
        out = self.assess(
            case_id=case_id,
            issue="Is the statute still in force?",
            evidence_basis=[doc],
            inferred_conclusion="The statute still applies",
            counter_hypothesis="It was repealed",
        )
        self.assertIn(
            "CURRENTNESS_UNVERIFIED", {r["code"] for r in out["confidence_calibration"]["reasons"]}
        )
        self.assertNotEqual(out["label"], "VERIFIED_CURRENT")


class Finding3AuditPathTests(_EntryCase):
    """Every material inference flows through the governed, audited path."""

    def _valid_assessment(self) -> dict:
        case_id = self.make_case("Audited inference")
        doc = self.register_doc(case_id, "receipt.txt", "A receipt.")
        return self.assess(
            case_id=case_id,
            issue="Was the payment made?",
            evidence_basis=[doc],
            inferred_conclusion="The payment was probably made",
            counter_hypothesis="The receipt may relate to another transfer",
        )

    def test_8_inference_assess_creates_an_audit_event(self) -> None:
        before = self.audit_count()
        self._valid_assessment()
        self.assertGreater(self.audit_count(), before)

    def test_9_inference_assess_returns_run_id(self) -> None:
        out = self._valid_assessment()
        self.assertTrue(out["run_id"])
        self.assertTrue(str(out["run_id"]).startswith("run_"))
        self.assertEqual(out["correlation_id"], out["run_id"])

    def test_10_inference_follows_the_authorized_execution_path(self) -> None:
        out = self._valid_assessment()
        self.assertEqual(out["execution_path"], "PROPOSAL->POLICY->AUDITED_EXECUTION->AUDIT")
        self.assertTrue(out["proposal_id"].startswith("inference_proposal_"))
        self.assertIn(out["policy_decision"], {"ALLOW", "DENY", "REQUIRE_HUMAN"})
        self.assertTrue(out["audit_event_ids"])

    def test_audit_record_binds_to_the_inference_run(self) -> None:
        out = self._valid_assessment()
        rows = self.audit_rows_for_run(out["run_id"])
        self.assertTrue(rows, "no audit row bound to the inference run")
        event_ids = {row[0] for row in rows}
        self.assertTrue(event_ids.intersection(out["audit_event_ids"]))
        self.assertEqual({row[1] for row in rows}, {"CONTROLLED_INFERENCE_ASSESSED"})

    def test_blocked_inference_is_also_audited(self) -> None:
        case_id = self.make_case("Blocked but audited")
        doc = self.register_doc(case_id, "note.txt", "A note.")
        before = self.audit_count()
        out = self.assess(
            case_id=case_id,
            issue="Is the accused guilty?",
            evidence_basis=[doc],
            inferred_conclusion="The accused is guilty",
        )
        self.assertEqual(out["policy_decision"], "DENY")
        self.assertGreater(self.audit_count(), before)
        self.assertTrue(self.audit_rows_for_run(out["run_id"]))

    def test_controlled_failure_on_unknown_case_is_audited(self) -> None:
        before = self.audit_count()
        out = self.entry.handle(
            {
                "operation": "inference_assess",
                "payload": {
                    "case_id": "case_does_not_exist_00000000",
                    "issue": "Anything",
                    "evidence_basis": [],
                    "inferred_conclusion": "Anything",
                },
            }
        )
        self.assertFalse(out["ok"], out)
        self.assertGreater(self.audit_count(), before)

    def test_audit_details_carry_no_document_text_or_reasoning(self) -> None:
        secret = "SECRET-CLIENT-NARRATIVE-DO-NOT-LOG"
        case_id = self.make_case("Audit privacy")
        doc = self.register_doc(case_id, "note.txt", f"Body containing {secret}.")
        out = self.assess(
            case_id=case_id,
            issue=f"Issue containing {secret}",
            evidence_basis=[doc],
            inferred_conclusion=f"Conclusion containing {secret}",
            counter_hypothesis=f"Counter containing {secret}",
        )
        for row in self.audit_rows_for_run(out["run_id"]):
            self.assertNotIn(secret, row[3])

    def test_gate_cannot_be_reached_without_the_execution_token(self) -> None:
        gate = ControlledInferenceGate(self.entry.service.repository)
        request = InferenceRequest(
            case_id="case_anything",
            issue="Direct bypass attempt",
            evidence_basis=[],
            inferred_conclusion="Bypassed",
        )
        with self.assertRaises(ExecutionTokenError):
            gate.check_preconditions(request, object())  # type: ignore[arg-type]

    def test_entrypoint_exposes_no_direct_gate_handle(self) -> None:
        from iran_legal_reconciliation.governed_inference import GovernedInferenceOrchestrator

        self.assertIsInstance(self.entry.inference, GovernedInferenceOrchestrator)
        self.assertFalse(isinstance(self.entry.inference, ControlledInferenceGate))

    def test_11_cross_case_inference_references_remain_blocked(self) -> None:
        case_a = self.make_case("Case A isolation")
        case_b = self.make_case("Case B isolation")
        foreign = self.register_doc(case_b, "b.txt", "foreign evidence body")
        out = self.assess(
            case_id=case_a,
            issue="Cross-case borrowing attempt",
            evidence_basis=[foreign],
            inferred_conclusion="Conclusion built on foreign evidence",
            counter_hypothesis="Foreign evidence is irrelevant",
        )
        self.assertEqual(out["label"], ClaimLabel.NOT_ASSESSED.value)
        self.assertIn(foreign, out["unresolved_evidence"])
        self.assertNotIn(case_b, json.dumps(out, default=str))


class Finding4AgentContractTests(unittest.TestCase):
    """The Cursor Agent runtime contract must be internally consistent."""

    @classmethod
    def setUpClass(cls) -> None:
        if not AGENT_FILE.is_file():
            raise unittest.SkipTest("agent file unavailable in this workspace")
        cls.text = AGENT_FILE.read_text(encoding="utf-8")

    def test_15_no_self_contradictory_runtime_claims(self) -> None:
        lowered = self.text.lower()
        self.assertNotIn("no 58 tools", lowered)
        self.assertNotIn("does not operate the historical agent runtime", lowered)
        self.assertNotIn("runtime.engine.cli", lowered)

    def test_15b_binds_to_the_verified_full_runtime(self) -> None:
        self.assertIn("FULL Iran Legal Agent Runtime v0.3.0-rc2", self.text)
        self.assertIn("iran_legal_reconciliation.runtime_entry", self.text)

    def test_15c_states_availability_is_not_authorization(self) -> None:
        lowered = self.text.lower()
        self.assertIn("does **not** imply live authorization", lowered)
        self.assertIn("fail-closed", lowered)
        self.assertIn("live_adapter_count: 0", lowered)

    def test_15d_retains_read_only_fallback_and_no_invented_execution(self) -> None:
        self.assertIn("RUNTIME: UNAVAILABLE", self.text)
        self.assertIn("never invent runtime execution", self.text.lower())

    def test_15e_documents_runtime_owned_consequentiality_and_confidence(self) -> None:
        lowered = self.text.lower()
        self.assertIn("decided by the runtime", lowered)
        self.assertIn("requested_confidence", lowered)


class Finding5ManifestTests(unittest.TestCase):
    """Declared file count must equal the actual governed count."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest_path = CANDIDATE_ROOT / "RECONCILIATION-MANIFEST.json"
        if not cls.manifest_path.is_file():
            raise unittest.SkipTest("manifest not built yet")
        cls.manifest = json.loads(cls.manifest_path.read_text(encoding="utf-8"))

    def test_16_declared_count_equals_actual_governed_count(self) -> None:
        actual_hash, actual_count = tree_hash(CANDIDATE_ROOT)
        self.assertEqual(self.manifest["CANDIDATE"]["file_count"], actual_count)
        self.assertEqual(self.manifest["CANDIDATE"]["tree_sha256"], actual_hash)

    def test_16b_counting_rule_is_documented_in_the_manifest(self) -> None:
        rule = self.manifest["CANDIDATE"]["file_count_rule"]
        self.assertEqual(rule, COUNTING_RULE)
        self.assertIn("RECONCILIATION-MANIFEST.json", rule["self_excluded_names"])

    def test_16c_governed_tree_excludes_caches_and_transient_artifacts(self) -> None:
        from iran_legal_reconciliation.governed_tree import governed_files

        for path in governed_files(CANDIDATE_ROOT):
            self.assertNotIn("__pycache__", path.parts)
            self.assertNotIn(".pytest_cache", path.parts)
            self.assertNotIn("private-data", path.parts)
            self.assertNotIn(path.suffix, {".pyc", ".pyo", ".sqlite3", ".sqlite3-journal"})
            self.assertNotEqual(path.name, "RECONCILIATION-MANIFEST.json")

    def test_16d_hash_is_stable_across_repeated_enumeration(self) -> None:
        first = tree_hash(CANDIDATE_ROOT)
        second = tree_hash(CANDIDATE_ROOT)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
