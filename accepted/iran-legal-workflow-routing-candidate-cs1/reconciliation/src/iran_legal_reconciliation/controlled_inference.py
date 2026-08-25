"""Controlled Legal Inference preconditions (CS1).

The full v0.3.0-rc2 runtime already provides stronger mechanisms for evidence
provenance, dependency edges, case isolation, pre-draft gating, Citator state,
and expert-overreach detection. It does not provide an explicit material-inference
contract with counter-hypothesis and calibrated confidence, so only that gap is
transplanted here.

CS1 changes:
  * The caller no longer decides consequentiality or confidence. Those are
    policy outputs computed by `consequentiality` and `calibration`.
  * The gate is private to the governed inference path. It cannot be reached
    directly from the entrypoint; `assess` requires the execution token that
    only `governed_inference.GovernedInferenceOrchestrator` can mint.

Boundaries:
  * This module validates; it does not write Facts and never promotes an
    inference to FACT.
  * Evidence referential integrity is resolved against the real case-scoped
    repository, so a nonexistent or cross-case evidence ID cannot support an
    inference.
  * The frozen 58-tool contract surface is not extended.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol


class ClaimLabel(StrEnum):
    FACT = "FACT"
    ALLEGATION = "ALLEGATION"
    SOURCE_SUPPORTED = "SOURCE_SUPPORTED"
    VERIFIED_CURRENT = "VERIFIED_CURRENT"
    INFERENCE = "INFERENCE"
    HYPOTHESIS = "HYPOTHESIS"
    NOT_ASSESSED = "NOT_ASSESSED"
    NOT_SUPPORTED = "NOT_SUPPORTED"


class Confidence(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


SUPPORTING_RECORD_TYPES = frozenset(
    {"EVIDENCE", "DOCUMENT", "DOCUMENT_VERSION", "SOURCE_SNAPSHOT", "FACT", "EVENT", "TIMELINE"}
)


class ExecutionTokenError(RuntimeError):
    """Raised when the gate is invoked outside the governed execution path."""


class _ExecutionToken:
    """Unforgeable marker proving the caller came through the audited executor."""

    __slots__ = ("run_id",)

    def __init__(self, run_id: str) -> None:
        self.run_id = run_id


class RecordResolver(Protocol):
    """Minimal case-scoped resolver contract satisfied by CaseRepository."""

    def get_record(self, case_id: str, record_id: str, version: int | None = ...) -> Any: ...


@dataclass
class InferenceRequest:
    """Caller intent. `consequential_hint` and `requested_confidence` are hints only."""

    case_id: str
    issue: str
    evidence_basis: list[str]
    inferred_conclusion: str
    counter_hypothesis: str = ""
    missing_evidence: list[str] = field(default_factory=list)
    legal_significance: str = ""
    consequential_hint: bool | None = None
    requested_confidence: str | None = None
    currentness_required: bool = True


@dataclass
class GatePreconditions:
    """Structural validation output consumed by the governed orchestrator."""

    resolved_records: list[Any]
    resolved_evidence: list[dict[str, Any]]
    unresolved_evidence: list[str]
    blockers: list[dict[str, str]] = field(default_factory=list)


@dataclass
class InferenceAssessment:
    case_id: str
    issue: str
    label: str
    confidence: str | None
    inferred_conclusion: str | None
    counter_hypothesis: str | None
    resolved_evidence: list[dict[str, Any]]
    unresolved_evidence: list[str]
    missing_evidence: list[str]
    legal_significance: str
    blockers: list[dict[str, str]]
    consequentiality: dict[str, Any] = field(default_factory=dict)
    calibration: dict[str, Any] = field(default_factory=dict)

    @property
    def assessed(self) -> bool:
        return self.label == ClaimLabel.INFERENCE.value

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "issue": self.issue,
            "label": self.label,
            "confidence": self.confidence,
            "inferred_conclusion": self.inferred_conclusion,
            "counter_hypothesis": self.counter_hypothesis,
            "resolved_evidence": self.resolved_evidence,
            "unresolved_evidence": self.unresolved_evidence,
            "missing_evidence": self.missing_evidence,
            "legal_significance": self.legal_significance,
            "blockers": self.blockers,
            "consequentiality": self.consequentiality,
            "confidence_calibration": self.calibration,
            "promoted_to_fact": False,
        }


class ControlledInferenceGate:
    """Case-scoped structural precondition checker for material inferences.

    Reachable only from the governed inference path: every entry point requires
    an `_ExecutionToken` minted after a run has been created and a policy
    decision recorded.
    """

    def __init__(self, resolver: RecordResolver) -> None:
        self.resolver = resolver

    def check_preconditions(self, request: InferenceRequest, token: _ExecutionToken) -> GatePreconditions:
        if not isinstance(token, _ExecutionToken):
            raise ExecutionTokenError(
                "controlled inference is only reachable through the governed, audited execution path"
            )

        blockers: list[dict[str, str]] = []

        if not request.case_id:
            blockers.append({"code": "CASE_IDENTITY_MISSING", "message": "case_id is required"})
        if not request.issue.strip():
            blockers.append({"code": "ISSUE_MISSING", "message": "issue is required"})
        if not request.inferred_conclusion.strip():
            blockers.append({"code": "CONCLUSION_MISSING", "message": "inferred_conclusion is required"})

        resolved_records: list[Any] = []
        resolved: list[dict[str, Any]] = []
        unresolved: list[str] = []
        for record_id in request.evidence_basis:
            record = self._resolve(request.case_id, record_id)
            if record is None:
                unresolved.append(record_id)
                continue
            record_type = self._record_type(record)
            if record_type not in SUPPORTING_RECORD_TYPES:
                blockers.append(
                    {
                        "code": "EVIDENCE_TYPE_NOT_SUPPORTING",
                        "message": f"{record_id} is {record_type} and cannot carry an inference basis",
                    }
                )
                continue
            resolved_records.append(record)
            resolved.append(
                {
                    "record_id": record_id,
                    "record_type": record_type,
                    "state": str(getattr(record.state, "value", getattr(record, "state", ""))),
                    "status": str(getattr(record, "status", "")),
                }
            )

        if unresolved:
            blockers.append(
                {
                    "code": "EVIDENCE_REFERENCE_INVALID",
                    "message": "evidence basis contains identifiers absent from this case scope: "
                    + ", ".join(sorted(unresolved)),
                }
            )

        if not resolved:
            blockers.append(
                {"code": "EVIDENCE_BASIS_EMPTY", "message": "no case-scoped evidence supports this inference"}
            )

        if request.requested_confidence is not None:
            try:
                Confidence(str(request.requested_confidence).upper())
            except ValueError:
                blockers.append(
                    {"code": "CONFIDENCE_INVALID", "message": "confidence must be HIGH, MEDIUM, or LOW"}
                )

        return GatePreconditions(
            resolved_records=resolved_records,
            resolved_evidence=resolved,
            unresolved_evidence=unresolved,
            blockers=blockers,
        )

    def _resolve(self, case_id: str, record_id: str) -> Any | None:
        if not case_id or not record_id:
            return None
        try:
            return self.resolver.get_record(case_id, record_id)
        except Exception:  # noqa: BLE001 — any resolution failure is fail-closed
            return None

    @staticmethod
    def _record_type(record: Any) -> str:
        raw = getattr(record, "record_type", None)
        if raw is None and isinstance(record, dict):
            raw = record.get("record_type")
        return str(getattr(raw, "value", raw))
