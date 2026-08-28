"""Public contracts for the bounded Element/Burden/Position Kernel."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from .state import BurdenStatus, ElementStatus, EvidenceSufficiency, PositionStatus

@dataclass(frozen=True)
class ElementSpec:
    element_id: str
    requirement: str
    burden_owner: str = "NOT_ASSESSED"
    fact_refs: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()
    inference_run_ids: tuple[str, ...] = ()
    applicable: bool = True

@dataclass(frozen=True)
class ContradictionSpec:
    contradiction_id: str
    left_ref: str
    right_ref: str
    contested_element_ids: tuple[str, ...]
    resolved: bool = False

@dataclass(frozen=True)
class CounterpositionSpec:
    counterposition_id: str
    statement: str
    contested_element_ids: tuple[str, ...]
    evidence_refs: tuple[str, ...] = ()
    inference_run_ids: tuple[str, ...] = ()

@dataclass(frozen=True)
class PositionRequest:
    case_id: str
    rule_statement: str
    elements: tuple[ElementSpec, ...]
    rule_origin: str
    authority_refs: tuple[str, ...] = ()
    currentness_required: bool = True
    position_id: str = ""
    question_id: str | None = None
    matter_id: str | None = None
    contradictions: tuple[ContradictionSpec, ...] = ()
    counterpositions: tuple[CounterpositionSpec, ...] = ()

    @classmethod
    def from_payload(cls, case_id: str, payload: dict[str, Any]) -> "PositionRequest":
        if not isinstance(payload.get("elements"), list):
            raise ValueError("elements must be an array")
        forbidden = {"status", "burden_status", "evidence_sufficiency", "position_status"}
        elements: list[ElementSpec] = []
        seen: set[str] = set()
        for raw in payload["elements"]:
            if not isinstance(raw, dict) or forbidden.intersection(raw):
                raise ValueError("caller may not supply computed element state")
            eid = str(raw.get("element_id") or "").strip()
            requirement = str(raw.get("requirement") or "").strip()
            if not eid or not requirement or eid in seen:
                raise ValueError("elements require unique element_id and requirement")
            seen.add(eid)
            elements.append(ElementSpec(eid, requirement, str(raw.get("burden_owner") or "NOT_ASSESSED").upper(), _refs(raw.get("fact_refs")), _refs(raw.get("evidence_refs")), _refs(raw.get("inference_run_ids")), bool(raw.get("applicable", True))))
        origin = str(payload.get("rule_origin") or "NOT_ASSESSED").upper()
        if origin not in {"PROJECT_SOURCE", "OFFICIAL_SNAPSHOT", "WORKFLOW_CONTRACT", "HUMAN_SUPPLIED", "NOT_ASSESSED"}:
            raise ValueError("invalid rule_origin")
        contradictions = tuple(_contradiction(v) for v in _objects(payload.get("contradictions")))
        counterpositions = tuple(_counterposition(v) for v in _objects(payload.get("counterpositions")))
        return cls(case_id, str(payload.get("rule_statement") or "").strip(), tuple(elements), origin, _refs(payload.get("authority_refs")), bool(payload.get("currentness_required", True)), str(payload.get("position_id") or ""), _optional(payload.get("question_id")), _optional(payload.get("matter_id")), contradictions, counterpositions)

@dataclass
class ElementAssessment:
    element_id: str
    requirement: str
    status: ElementStatus
    burden_owner: str
    burden_status: BurdenStatus
    evidence_sufficiency: EvidenceSufficiency
    fact_refs: list[str] = field(default_factory=list)
    evidence_refs: list[str] = field(default_factory=list)
    inference_run_ids: list[str] = field(default_factory=list)
    blockers: list[dict[str, str]] = field(default_factory=list)
    disputes: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"element_id": self.element_id, "requirement": self.requirement, "status": self.status.value, "burden_owner": self.burden_owner, "burden_status": self.burden_status.value, "evidence_sufficiency": self.evidence_sufficiency.value, "fact_refs": self.fact_refs, "evidence_refs": self.evidence_refs, "inference_run_ids": self.inference_run_ids, "blockers": self.blockers, "disputes": self.disputes}

@dataclass
class PositionAssessment:
    position_id: str
    case_id: str
    status: PositionStatus
    authority_status: str
    elements: list[ElementAssessment]
    contradictions: list[dict[str, Any]]
    counterpositions: list[dict[str, Any]]
    blockers: list[dict[str, str]]
    state_version: int
    dependency_fingerprint: str
    run_id: str
    audit_correlation_id: list[str]
    kernel_version: str = "1.0.0"

    def to_dict(self) -> dict[str, Any]:
        return {"position_id": self.position_id, "case_id": self.case_id, "position_status": self.status.value, "authority_status": self.authority_status, "elements": [e.to_dict() for e in self.elements], "contradictions": self.contradictions, "counterpositions": self.counterpositions, "blockers": self.blockers, "state_version": self.state_version, "dependency_fingerprint": self.dependency_fingerprint, "run_id": self.run_id, "audit_correlation_id": self.audit_correlation_id, "kernel_version": self.kernel_version}

def _refs(value: Any) -> tuple[str, ...]:
    if value is None: return ()
    if not isinstance(value, list): raise ValueError("reference collections must be arrays")
    return tuple(str(v) for v in value if str(v).strip())

def _objects(value: Any) -> list[dict[str, Any]]:
    if value is None: return []
    if not isinstance(value, list) or any(not isinstance(v, dict) for v in value):
        raise ValueError("structured collections must contain objects")
    return value

def _optional(value: Any) -> str | None:
    return None if value is None else str(value)

def _contradiction(raw: dict[str, Any]) -> ContradictionSpec:
    cid = str(raw.get("contradiction_id") or "").strip()
    left = str(raw.get("left_ref") or "").strip()
    right = str(raw.get("right_ref") or "").strip()
    if not cid or not left or not right: raise ValueError("contradiction requires id and two refs")
    return ContradictionSpec(cid, left, right, _refs(raw.get("contested_element_ids")), bool(raw.get("resolved", False)))

def _counterposition(raw: dict[str, Any]) -> CounterpositionSpec:
    cid = str(raw.get("counterposition_id") or "").strip()
    statement = str(raw.get("statement") or "").strip()
    if not cid or not statement: raise ValueError("counterposition requires id and statement")
    return CounterpositionSpec(cid, statement, _refs(raw.get("contested_element_ids")), _refs(raw.get("evidence_refs")), _refs(raw.get("inference_run_ids")))
