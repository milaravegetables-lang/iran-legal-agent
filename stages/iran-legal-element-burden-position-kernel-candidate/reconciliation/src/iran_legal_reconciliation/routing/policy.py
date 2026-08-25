"""Deterministic eligibility, ranking, exclusion, explicit validation, fallback."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from . import MAX_AUTO_CANDIDATES, MAX_MULTI_DOMAIN_CANDIDATES
from .features import NormalizedIntake
from .index import RoutingIndex, RoutingRecord
from .overlay import AUTO, DISABLED, EXPLICIT, NOT_AUTO

CONTRACT_FAMILIES = frozenset({"contract"})
CRIMINAL_FAMILIES = frozenset({"criminal"})
FAMILY_TAGS = frozenset({"domain.family", "issue.custody", "doc.family_court"})
# Positive domain proof only. Generic terminate/delivery actions are refiners, not domain.
CONTRACT_TAGS = frozenset({"domain.contract", "doc.contract"})
CRIMINAL_TAGS = frozenset({"domain.criminal", "intent.criminal_complaint", "doc.police_record", "domain.cyber"})
DOMAIN_TAGS = (
    "domain.contract",
    "domain.family",
    "domain.criminal",
    "domain.labor",
    "domain.tax",
    "domain.admin",
    "domain.medical",
    "domain.cyber",
    "domain.traffic",
    "domain.enforcement",
    "domain.insolvency",
    "domain.special",
)


@dataclass
class Exclusion:
    workflow_id: str
    reason_code: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"workflow_id": self.workflow_id, "reason_code": self.reason_code, "detail": self.detail}


@dataclass
class Selection:
    workflow_id: str
    reason: str
    matched_features: list[str]
    prerequisites: list[str]
    source_support: str
    specificity: int
    priority: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "selection_reason": self.reason,
            "matched_routing_features": self.matched_features,
            "prerequisites_declared": self.prerequisites,
            "source_support": self.source_support,
            "specificity": self.specificity,
            "priority": self.priority,
        }


@dataclass
class PolicyDecision:
    selected: list[Selection] = field(default_factory=list)
    eligible_ids: list[str] = field(default_factory=list)
    excluded: list[Exclusion] = field(default_factory=list)
    fallback: bool = False
    fallback_status: str = "NOT_APPLICABLE"
    mode: str = "AUTO"
    validation: dict[str, Any] = field(default_factory=dict)


def _matched_features(record: RoutingRecord, intake: NormalizedIntake) -> list[str]:
    matched = sorted(record.positive_tags.intersection(intake.tags))
    for phrase in record.positive_phrases:
        if phrase and phrase in intake.normalized_text:
            matched.append(f"phrase:{phrase}")
    return matched


def contract_auto_scope_allows(intake: NormalizedIntake) -> bool:
    """Positive contract-domain + compatible-target gate.

    Generic action tags never satisfy this. Mutation tests patch this symbol.
    """
    return bool(intake.contract_domain_established)


def _domain_isolation_block(record: RoutingRecord, intake: NormalizedIntake) -> str | None:
    tags = intake.tags
    family_context = bool(FAMILY_TAGS.intersection(tags))
    contract_context = bool(contract_auto_scope_allows(intake))
    criminal_context = bool(CRIMINAL_TAGS.intersection(tags))
    if record.domain_family in CONTRACT_FAMILIES and not contract_context:
        return "CONTRACT_SCOPE_NOT_ESTABLISHED"
    if family_context and not contract_context and record.domain_family in CONTRACT_FAMILIES:
        return "FAMILY_EXCLUDES_CONTRACT"
    if not criminal_context and record.domain_family in CRIMINAL_FAMILIES:
        return "CRIMINAL_ELEMENTS_ABSENT"
    if contract_context and not criminal_context and record.domain_family in CRIMINAL_FAMILIES:
        return "CONTRACT_EXCLUDES_CRIMINAL"
    return None


def _is_multi_domain(tags: frozenset[str]) -> bool:
    return sum(1 for tag in DOMAIN_TAGS if tag in tags) >= 2


def rank_and_bound(eligible: list[tuple[RoutingRecord, list[str]]], tags: frozenset[str]) -> list[Selection]:
    if not eligible:
        return []
    best = max(record.specificity for record, _ in eligible)
    multi = _is_multi_domain(tags)
    band = eligible if multi else [(r, m) for r, m in eligible if r.specificity == best]
    band.sort(key=lambda item: (-item[0].specificity, item[0].workflow_id))
    cap = MAX_MULTI_DOMAIN_CANDIDATES if multi else MAX_AUTO_CANDIDATES
    selected: list[Selection] = []
    for priority, (record, matched) in enumerate(band[:cap], start=1):
        selected.append(
            Selection(
                workflow_id=record.workflow_id,
                reason=(
                    f"AUTO:{record.domain_family}:specificity={record.specificity}"
                    + (":multi-domain" if multi else ":top-specificity-band")
                ),
                matched_features=matched,
                prerequisites=list(record.prerequisites),
                source_support=record.source_support,
                specificity=record.specificity,
                priority=priority,
            )
        )
    return selected


def auto_route(index: RoutingIndex, intake: NormalizedIntake) -> PolicyDecision:
    excluded: list[Exclusion] = []
    eligible: list[tuple[RoutingRecord, list[str]]] = []
    for record in index.records:
        if record.routing_status != AUTO:
            excluded.append(
                Exclusion(record.workflow_id, record.routing_status, record.reason)
            )
            continue
        isolation = _domain_isolation_block(record, intake)
        if isolation:
            excluded.append(Exclusion(record.workflow_id, isolation, "domain isolation"))
            continue
        if record.exclusion_tags.intersection(intake.tags):
            excluded.append(
                Exclusion(record.workflow_id, "EXCLUSION_PREDICATE", "exclusion tag present")
            )
            continue
        matched = _matched_features(record, intake)
        if not matched:
            excluded.append(Exclusion(record.workflow_id, "PREDICATE_NOT_MATCHED", "no positive predicate"))
            continue
        eligible.append((record, matched))

    selected = rank_and_bound(eligible, intake.tags)
    selected_ids = {item.workflow_id for item in selected}
    for record, _matched in eligible:
        if record.workflow_id not in selected_ids:
            excluded.append(
                Exclusion(record.workflow_id, "OUTRANKED_OR_BUDGET", "more specific or budget-capped")
            )
    fallback = not selected
    return PolicyDecision(
        selected=selected,
        eligible_ids=[record.workflow_id for record, _ in eligible],
        excluded=excluded,
        fallback=fallback,
        fallback_status="WORKFLOW_NOT_DEFINED" if fallback else "NOT_APPLICABLE",
        mode="AUTO",
        validation={"deterministic": True, "keyword_sole_mechanism": False, "max_auto": MAX_AUTO_CANDIDATES},
    )


def explicit_route(index: RoutingIndex, intake: NormalizedIntake) -> PolicyDecision:
    excluded: list[Exclusion] = []
    selected: list[Selection] = []
    validation: dict[str, Any] = {
        "mode": "EXPLICIT",
        "explicit_request_is_authorization": False,
        "invalid_ids": [],
        "incompatible_ids": [],
        "source_support_limitations": [],
    }
    for identifier in intake.requested_workflow_ids:
        record = index.by_id.get(identifier)
        if record is None:
            excluded.append(Exclusion(identifier, "WORKFLOW_UNKNOWN", "id is not in the exact 48-record registry"))
            validation["invalid_ids"].append(identifier)
            continue
        if record.routing_status == DISABLED:
            excluded.append(Exclusion(identifier, "DISABLED_BY_POLICY", record.reason))
            continue
        isolation = _domain_isolation_block(record, intake)
        if isolation:
            excluded.append(Exclusion(identifier, "EXPLICIT_INCOMPATIBLE", isolation))
            validation["incompatible_ids"].append(identifier)
            continue
        if record.source_support != "SUPPORTED":
            validation["source_support_limitations"].append(
                {"workflow_id": identifier, "source_support": record.source_support}
            )
        selected.append(
            Selection(
                workflow_id=identifier,
                reason=f"EXPLICIT:{record.routing_status}",
                matched_features=["explicit_request"],
                prerequisites=list(record.prerequisites),
                source_support=record.source_support,
                specificity=record.specificity,
                priority=len(selected) + 1,
            )
        )
    fallback = not selected
    validation["ok"] = not validation["invalid_ids"] and not validation["incompatible_ids"]
    return PolicyDecision(
        selected=selected,
        eligible_ids=[item.workflow_id for item in selected],
        excluded=excluded,
        fallback=fallback,
        fallback_status="WORKFLOW_NOT_DEFINED" if fallback else "NOT_APPLICABLE",
        mode="EXPLICIT",
        validation=validation,
    )
