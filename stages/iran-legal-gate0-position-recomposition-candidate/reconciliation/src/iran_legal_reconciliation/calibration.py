"""Server-side confidence calibration (CS1, Finding 2).

Confidence is computed by the runtime from actual persisted case state. A
caller-supplied HIGH/MEDIUM/LOW is recorded as `requested_confidence` and is
never authoritative. The caller can only ever lower the result, never raise it.

Calibration is qualitative (HIGH | MEDIUM | LOW) with auditable reasons. The
runtime implements no quantitative confidence model, so none is claimed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

CONFIDENCE_ORDER = ("LOW", "MEDIUM", "HIGH")

# Record types that can carry independent verification weight for an inference.
VERIFIABLE_SUPPORT_TYPES = frozenset({"EVIDENCE", "DOCUMENT", "DOCUMENT_VERSION", "FACT"})

# Record states that disqualify a record from supporting an inference at all.
DISQUALIFYING_STATES = frozenset({"BLOCKED", "INVALID", "STALE", "SUPERSEDED"})

# Statuses that indicate a support record was actually verified rather than
# merely registered. Registration alone is not verification.
VERIFIED_STATUSES = frozenset({"VERIFIED", "EXTRACTED", "AUTHENTICATED", "CONFIRMED"})

# Minimum independently verified support records required before HIGH is even
# structurally reachable.
HIGH_MINIMUM_VERIFIED_SUPPORT = 2


class CalibrationReason(StrEnum):
    NO_SUPPORT = "NO_SUPPORT"
    INVALID_REFERENCE = "INVALID_REFERENCE"
    TRIVIAL_BASIS = "TRIVIAL_BASIS"
    UNVERIFIED_BASIS = "UNVERIFIED_BASIS"
    DISQUALIFIED_SUPPORT = "DISQUALIFIED_SUPPORT"
    MISSING_MATERIAL_EVIDENCE = "MISSING_MATERIAL_EVIDENCE"
    UNRESOLVED_CONTRADICTION = "UNRESOLVED_CONTRADICTION"
    CURRENTNESS_UNVERIFIED = "CURRENTNESS_UNVERIFIED"
    COUNTER_HYPOTHESIS_UNRESOLVED = "COUNTER_HYPOTHESIS_UNRESOLVED"
    COUNTER_HYPOTHESIS_ABSENT = "COUNTER_HYPOTHESIS_ABSENT"
    UNSUPPORTED_FACTUAL_LINK = "UNSUPPORTED_FACTUAL_LINK"
    CALLER_LOWERED = "CALLER_LOWERED"
    SUPPORT_SUFFICIENT = "SUPPORT_SUFFICIENT"


@dataclass
class CalibrationResult:
    confidence: str
    requested_confidence: str | None
    ceiling: str
    reasons: list[dict[str, str]] = field(default_factory=list)
    signals: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "confidence": self.confidence,
            "requested_confidence": self.requested_confidence,
            "requested_confidence_is_authoritative": False,
            "calibrated_ceiling": self.ceiling,
            "calibration_model": "QUALITATIVE_DETERMINISTIC",
            "reasons": self.reasons,
            "signals": self.signals,
        }


def _cap(current: str, ceiling: str) -> str:
    return current if CONFIDENCE_ORDER.index(current) <= CONFIDENCE_ORDER.index(ceiling) else ceiling


class ConfidenceCalibrator:
    """Deterministic, repository-driven confidence calibration."""

    def calibrate(
        self,
        *,
        resolved_support: list[Any],
        unresolved_references: list[str],
        cross_case_references: list[str],
        missing_evidence: list[str],
        unresolved_contradictions: list[dict[str, Any]],
        currentness_required: bool,
        currentness_verified: bool,
        counter_hypothesis: str | None,
        counter_hypothesis_resolved: bool,
        consequential: bool,
        requested_confidence: str | None,
    ) -> CalibrationResult:
        reasons: list[dict[str, str]] = []

        qualifying = []
        disqualified = []
        verified = []
        for record in resolved_support:
            state = str(getattr(record.state, "value", getattr(record, "state", "")))
            status = str(getattr(record, "status", "") or "").upper()
            record_type = str(getattr(record.record_type, "value", getattr(record, "record_type", "")))
            if state in DISQUALIFYING_STATES:
                disqualified.append(record)
                continue
            if record_type not in VERIFIABLE_SUPPORT_TYPES:
                continue
            qualifying.append(record)
            if status in VERIFIED_STATUSES:
                verified.append(record)

        signals: dict[str, Any] = {
            "support_referenced": len(resolved_support) + len(unresolved_references),
            "support_resolved": len(resolved_support),
            "support_qualifying": len(qualifying),
            "support_verified": len(verified),
            "support_disqualified": len(disqualified),
            "unresolved_references": len(unresolved_references),
            "cross_case_references": len(cross_case_references),
            "missing_evidence_declared": len(missing_evidence),
            "unresolved_contradictions": len(unresolved_contradictions),
            "currentness_required": currentness_required,
            "currentness_verified": currentness_verified,
            "counter_hypothesis_present": bool((counter_hypothesis or "").strip()),
            "counter_hypothesis_resolved": counter_hypothesis_resolved,
            "consequential": consequential,
        }

        ceiling = "HIGH"

        if unresolved_references or cross_case_references:
            reasons.append({
                "code": CalibrationReason.INVALID_REFERENCE,
                "detail": "one or more evidence references do not resolve inside this case",
            })
            ceiling = "LOW"

        if not qualifying:
            reasons.append({
                "code": CalibrationReason.NO_SUPPORT,
                "detail": "no qualifying evidence, document, or fact record supports this inference",
            })
            ceiling = "LOW"

        if disqualified:
            reasons.append({
                "code": CalibrationReason.DISQUALIFIED_SUPPORT,
                "detail": f"{len(disqualified)} referenced record(s) are blocked, invalid, stale, or superseded",
            })
            ceiling = "LOW"

        if qualifying and not verified:
            reasons.append({
                "code": CalibrationReason.UNVERIFIED_BASIS,
                "detail": "supporting records are registered but not independently verified",
            })
            ceiling = _cap(ceiling, "LOW")

        if 0 < len(qualifying) < HIGH_MINIMUM_VERIFIED_SUPPORT:
            reasons.append({
                "code": CalibrationReason.TRIVIAL_BASIS,
                "detail": (
                    f"{len(qualifying)} qualifying support record(s); "
                    f"{HIGH_MINIMUM_VERIFIED_SUPPORT} verified are required before HIGH is reachable"
                ),
            })
            ceiling = _cap(ceiling, "LOW")

        if len(verified) < HIGH_MINIMUM_VERIFIED_SUPPORT:
            ceiling = _cap(ceiling, "MEDIUM")

        if missing_evidence:
            reasons.append({
                "code": CalibrationReason.MISSING_MATERIAL_EVIDENCE,
                "detail": f"{len(missing_evidence)} material evidence item(s) are recorded as missing",
            })
            ceiling = _cap(ceiling, "LOW")

        if unresolved_contradictions:
            reasons.append({
                "code": CalibrationReason.UNRESOLVED_CONTRADICTION,
                "detail": f"{len(unresolved_contradictions)} unresolved contradiction(s) remain in the case",
            })
            ceiling = _cap(ceiling, "LOW")

        if currentness_required and not currentness_verified:
            reasons.append({
                "code": CalibrationReason.CURRENTNESS_UNVERIFIED,
                "detail": "the inference depends on current-law status that has not been officially verified",
            })
            ceiling = _cap(ceiling, "LOW")

        if consequential:
            if not (counter_hypothesis or "").strip():
                reasons.append({
                    "code": CalibrationReason.COUNTER_HYPOTHESIS_ABSENT,
                    "detail": "a consequential inference carries no counter-hypothesis",
                })
                ceiling = "LOW"
            elif not counter_hypothesis_resolved:
                reasons.append({
                    "code": CalibrationReason.COUNTER_HYPOTHESIS_UNRESOLVED,
                    "detail": "the counter-hypothesis has not been resolved by the evidence on record",
                })
                ceiling = _cap(ceiling, "MEDIUM")

        if not reasons:
            reasons.append({
                "code": CalibrationReason.SUPPORT_SUFFICIENT,
                "detail": "verified support is sufficient and no weakening signal was found",
            })

        confidence = ceiling
        if requested_confidence in CONFIDENCE_ORDER:
            lowered = _cap(requested_confidence, ceiling)
            if CONFIDENCE_ORDER.index(lowered) < CONFIDENCE_ORDER.index(ceiling):
                reasons.append({
                    "code": CalibrationReason.CALLER_LOWERED,
                    "detail": "caller requested a lower confidence than the runtime ceiling; the lower value is used",
                })
                confidence = lowered

        return CalibrationResult(
            confidence=confidence,
            requested_confidence=requested_confidence,
            ceiling=ceiling,
            reasons=reasons,
            signals=signals,
        )
