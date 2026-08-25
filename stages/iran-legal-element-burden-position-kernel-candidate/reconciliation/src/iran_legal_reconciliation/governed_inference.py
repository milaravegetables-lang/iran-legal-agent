"""Governed inference execution path (CS1, Finding 3).

Before CS1 the entrypoint called the inference gate directly: no run was
created, no policy decision was recorded, and no audit event was written.

CS1 routes every material inference assessment through the runtime's own
governed primitives, mirroring `GuardedToolExecutor`:

    request
      -> proposal (content-hashed, identified)
      -> policy decision (consequentiality + structural preconditions)
      -> authorized execution (execution token minted only here)
      -> inference assessment + confidence calibration
      -> audit event
      -> result carrying run_id

Audit details follow the executor's privacy shape: hashes, codes, and counts
only. No document text, no legal reasoning, no private chain-of-thought.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from iran_legal_agent.repository import CaseRepository, sha_json

from .calibration import ConfidenceCalibrator
from .consequentiality import ConsequentialityPolicy
from .controlled_inference import (
    ClaimLabel,
    ControlledInferenceGate,
    InferenceAssessment,
    InferenceRequest,
    _ExecutionToken,
)

AUDIT_EVENT_TYPE = "CONTROLLED_INFERENCE_ASSESSED"
PROPOSAL_KIND = "CONTROLLED_INFERENCE_ASSESSMENT"


class PolicyDecision(StrEnum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_HUMAN = "REQUIRE_HUMAN"


class RunStatus(StrEnum):
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"
    DENIED = "DENIED"


@dataclass
class GovernedInferenceResult:
    ok: bool
    run_id: str | None
    proposal_id: str
    policy_decision: str
    audit_event_ids: list[str]
    assessment: dict[str, Any]
    error: dict[str, str] | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "run_id": self.run_id,
            "correlation_id": self.run_id,
            "proposal_id": self.proposal_id,
            "proposal_kind": PROPOSAL_KIND,
            "policy_decision": self.policy_decision,
            "audit_event_ids": self.audit_event_ids,
            "audit_event_id": self.audit_event_ids[-1] if self.audit_event_ids else None,
            "execution_path": "PROPOSAL->POLICY->AUDITED_EXECUTION->AUDIT",
            **self.assessment,
        }
        if self.error:
            payload["error"] = self.error
        return payload


class GovernedInferenceOrchestrator:
    """The only legitimate way to reach the Controlled Inference gate."""

    def __init__(
        self,
        repository: CaseRepository,
        *,
        actor_class: str = "LEGAL_OPERATOR",
    ) -> None:
        self.repository = repository
        self.actor_class = actor_class
        self.gate = ControlledInferenceGate(repository)
        self.policy = ConsequentialityPolicy(repository)
        self.calibrator = ConfidenceCalibrator()

    def assess(self, request: InferenceRequest) -> GovernedInferenceResult:
        proposal_id = "inference_proposal_" + uuid.uuid4().hex
        proposal_hash = sha_json(
            {
                "kind": PROPOSAL_KIND,
                "case_id": request.case_id,
                "issue": request.issue,
                "evidence_basis": sorted(request.evidence_basis),
                "conclusion_sha256": sha_json({"c": request.inferred_conclusion}),
            }
        )
        audit_ids: list[str] = []

        # Scope gate: an unknown or out-of-scope case never reaches the engine.
        try:
            self.repository.get_case(request.case_id)
        except Exception as exc:  # noqa: BLE001 — controlled failure, still audited
            audit_ids.append(
                self.repository.record_audit(
                    case_id=None,
                    run_id=None,
                    actor_class=self.actor_class,
                    event_type=AUDIT_EVENT_TYPE,
                    subject_id=proposal_id,
                    details={
                        "status": "FAIL_CLOSED",
                        "error_code": getattr(exc, "code", "SCOPE_DENIED_OR_NOT_FOUND"),
                        "proposal_sha256": proposal_hash,
                        "external_action": False,
                    },
                )
            )
            return GovernedInferenceResult(
                ok=False,
                run_id=None,
                proposal_id=proposal_id,
                policy_decision=PolicyDecision.DENY,
                audit_event_ids=audit_ids,
                assessment=self._not_assessed(
                    request,
                    [{"code": "CASE_SCOPE_DENIED", "message": "case is unavailable in the requested scope"}],
                    [],
                    [],
                    {},
                    {},
                ).to_dict(),
                error={
                    "code": getattr(exc, "code", "SCOPE_DENIED_OR_NOT_FOUND"),
                    "message": "case is unavailable in the requested scope",
                },
            )

        run_id = self.repository.create_run(
            request.case_id,
            proposal_hash,
            {"kind": PROPOSAL_KIND, "max_inference_assessments": 1},
        )

        # Policy stage. Consequentiality is decided here, by the runtime.
        consequentiality = self.policy.classify(
            case_id=request.case_id,
            issue=request.issue,
            inferred_conclusion=request.inferred_conclusion,
            legal_significance=request.legal_significance,
            caller_hint=request.consequential_hint,
        )

        token = _ExecutionToken(run_id)
        preconditions = self.gate.check_preconditions(request, token)

        unresolved_contradictions = self._unresolved_contradictions(request.case_id)
        currentness_verified = self._currentness_verified(request.case_id)

        counter_hypothesis = (request.counter_hypothesis or "").strip()
        counter_resolved = self._counter_hypothesis_resolved(
            counter_hypothesis, preconditions.resolved_records, request.missing_evidence
        )

        calibration = self.calibrator.calibrate(
            resolved_support=preconditions.resolved_records,
            unresolved_references=preconditions.unresolved_evidence,
            cross_case_references=[],
            missing_evidence=list(request.missing_evidence),
            unresolved_contradictions=unresolved_contradictions,
            currentness_required=request.currentness_required,
            currentness_verified=currentness_verified,
            counter_hypothesis=counter_hypothesis,
            counter_hypothesis_resolved=counter_resolved,
            consequential=consequentiality.consequential,
            requested_confidence=request.requested_confidence,
        )

        blockers = list(preconditions.blockers)
        if consequentiality.consequential and not counter_hypothesis:
            blockers.append(
                {
                    "code": "COUNTER_HYPOTHESIS_REQUIRED",
                    "message": (
                        "a consequential inference requires a material counter-hypothesis; "
                        f"consequentiality basis={consequentiality.basis}"
                    ),
                }
            )

        decision = PolicyDecision.DENY if blockers else PolicyDecision.ALLOW

        audit_ids.append(
            self.repository.record_audit(
                case_id=request.case_id,
                run_id=run_id,
                actor_class=self.actor_class,
                event_type=AUDIT_EVENT_TYPE,
                subject_id=proposal_id,
                details={
                    "status": "PASS" if decision is PolicyDecision.ALLOW else "BLOCKED",
                    "policy_decision": decision.value,
                    "proposal_sha256": proposal_hash,
                    "consequential": consequentiality.consequential,
                    "consequentiality_basis": consequentiality.basis,
                    "caller_consequential_hint": consequentiality.caller_hint,
                    "caller_hint_honored": consequentiality.caller_hint_honored,
                    "requested_confidence": request.requested_confidence,
                    "calibrated_confidence": calibration.confidence,
                    "calibration_reason_codes": [reason["code"] for reason in calibration.reasons],
                    "blocker_codes": [blocker["code"] for blocker in blockers],
                    "support_resolved": len(preconditions.resolved_records),
                    "support_unresolved": len(preconditions.unresolved_evidence),
                    "external_action": False,
                },
            )
        )

        if decision is PolicyDecision.DENY:
            assessment = self._not_assessed(
                request,
                blockers,
                preconditions.resolved_evidence,
                preconditions.unresolved_evidence,
                consequentiality.to_dict(),
                calibration.to_dict(),
            )
            self.repository.update_run(
                run_id,
                request.case_id,
                RunStatus.BLOCKED.value,
                {"policy_decision": decision.value, "blocker_codes": [b["code"] for b in blockers]},
            )
            return GovernedInferenceResult(
                ok=True,
                run_id=run_id,
                proposal_id=proposal_id,
                policy_decision=decision.value,
                audit_event_ids=audit_ids,
                assessment=assessment.to_dict(),
            )

        assessment = InferenceAssessment(
            case_id=request.case_id,
            issue=request.issue,
            label=ClaimLabel.INFERENCE.value,
            confidence=calibration.confidence,
            inferred_conclusion=request.inferred_conclusion,
            counter_hypothesis=counter_hypothesis or None,
            resolved_evidence=preconditions.resolved_evidence,
            unresolved_evidence=[],
            missing_evidence=list(request.missing_evidence),
            legal_significance=request.legal_significance,
            blockers=[],
            consequentiality=consequentiality.to_dict(),
            calibration=calibration.to_dict(),
        )
        self.repository.update_run(
            run_id,
            request.case_id,
            RunStatus.COMPLETED.value,
            {
                "policy_decision": decision.value,
                "label": assessment.label,
                "confidence": calibration.confidence,
                "consequential": consequentiality.consequential,
            },
        )
        return GovernedInferenceResult(
            ok=True,
            run_id=run_id,
            proposal_id=proposal_id,
            policy_decision=decision.value,
            audit_event_ids=audit_ids,
            assessment=assessment.to_dict(),
        )

    def _not_assessed(
        self,
        request: InferenceRequest,
        blockers: list[dict[str, str]],
        resolved: list[dict[str, Any]],
        unresolved: list[str],
        consequentiality: dict[str, Any],
        calibration: dict[str, Any],
    ) -> InferenceAssessment:
        return InferenceAssessment(
            case_id=request.case_id,
            issue=request.issue,
            label=ClaimLabel.NOT_ASSESSED.value,
            confidence=None,
            inferred_conclusion=None,
            counter_hypothesis=(request.counter_hypothesis or "").strip() or None,
            resolved_evidence=resolved,
            unresolved_evidence=unresolved,
            missing_evidence=list(request.missing_evidence),
            legal_significance=request.legal_significance,
            blockers=blockers,
            consequentiality=consequentiality,
            calibration=calibration,
        )

    def _unresolved_contradictions(self, case_id: str) -> list[dict[str, Any]]:
        try:
            records = self.repository.list_records(case_id, limit=1000)
        except Exception:  # noqa: BLE001 — unreadable state must not raise confidence
            return [{"subject_key": "UNKNOWN", "resolution": "UNREADABLE_CASE_STATE"}]
        conflicts: list[dict[str, Any]] = []
        for record in records:
            payload = record.payload or {}
            if payload.get("matrix_type") == "CONTRADICTION_MATRIX":
                for conflict in payload.get("conflicts", []):
                    if str(conflict.get("resolution", "UNRESOLVED")).upper() == "UNRESOLVED":
                        conflicts.append(conflict)
            if str(getattr(record.state, "value", record.state)) == "BLOCKED":
                conflicts.append({"subject_key": record.record_id, "resolution": "RECORD_BLOCKED"})
        return conflicts

    def _currentness_verified(self, case_id: str) -> bool:
        """Current-law status is verified only by an affirmative Citator result.

        No external adapter is live in this deployment, so this is expected to be
        False. It is computed rather than assumed so it becomes True only if the
        runtime genuinely records verification.
        """
        try:
            records = self.repository.list_records(case_id, limit=1000)
        except Exception:  # noqa: BLE001
            return False
        for record in records:
            if str(getattr(record.record_type, "value", record.record_type)) != "CITATOR_RESULT":
                continue
            if str(getattr(record.state, "value", record.state)) != "CURRENT":
                continue
            payload = record.payload or {}
            if str(payload.get("status", "")).upper() in {"VERIFIED_CURRENT", "GOOD_LAW"}:
                return True
        return False

    @staticmethod
    def _counter_hypothesis_resolved(
        counter_hypothesis: str, resolved_records: list[Any], missing_evidence: list[str]
    ) -> bool:
        """A counter-hypothesis counts as resolved only when evidence can bear on it.

        Requires verified support on record and no declared missing evidence.
        Absent that, the counter-hypothesis stands unresolved.
        """
        if not counter_hypothesis or missing_evidence:
            return False
        verified = [
            record
            for record in resolved_records
            if str(getattr(record, "status", "") or "").upper()
            in {"VERIFIED", "EXTRACTED", "AUTHENTICATED", "CONFIRMED"}
        ]
        return len(verified) >= 2
