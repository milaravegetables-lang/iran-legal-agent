"""Canonical routing index derived from the frozen 48-record registry + overlay."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .overlay import AUTO, DISABLED, EXPLICIT, NOT_AUTO, OVERLAY

CANDIDATE_ROOT = Path(__file__).resolve().parents[4]
REGISTRY_PATH = (
    CANDIDATE_ROOT
    / "runtime"
    / "vendor"
    / "legal-core"
    / "v2.0.0-rc2"
    / "iran-legal-system-director"
    / "manifests"
    / "workflow-registry.json"
)
CLASSIFICATION_PATH = CANDIDATE_ROOT / "reconciliation" / "workflow-classification.json"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class RoutingRecord:
    workflow_id: str
    title: str
    trigger: str
    intent: str
    supported_domains: tuple[str, ...]
    required_inputs: tuple[str, ...]
    required_gates: tuple[str, ...]
    source_support: str
    source_support_rule: str
    mapped_source_ids: tuple[str, ...]
    requires_official_source_class: bool
    routing_status: str
    legal_domain: str
    matter_type: str
    intent_action: str
    procedural_posture: str
    document_evidence_types: tuple[str, ...]
    prerequisites: tuple[str, ...]
    positive_tags: frozenset[str]
    positive_phrases: tuple[str, ...]
    exclusion_tags: frozenset[str]
    domain_family: str
    specificity: int
    fallback: str
    reason: str
    positive_fixture: dict[str, Any] | None
    negative_fixture: dict[str, Any] | None

    def to_index_row(self) -> dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "title": self.title,
            "registry_trigger": self.trigger,
            "registry_intent": self.intent,
            "supported_domains": list(self.supported_domains),
            "source_support": self.source_support,
            "source_support_rule": self.source_support_rule,
            "mapped_source_ids": list(self.mapped_source_ids),
            "requires_official_source_class": self.requires_official_source_class,
            "legal_domain": self.legal_domain,
            "matter_type": self.matter_type,
            "intent_action": self.intent_action,
            "procedural_posture": self.procedural_posture,
            "document_evidence_types": list(self.document_evidence_types),
            "prerequisites": list(self.prerequisites),
            "positive_routing_predicates": {
                "tags": sorted(self.positive_tags),
                "phrases": list(self.positive_phrases),
            },
            "exclusion_predicates": {"tags": sorted(self.exclusion_tags)},
            "routing_status": self.routing_status,
            "auto_reachable": self.routing_status == AUTO,
            "explicit_reachable": self.routing_status != DISABLED,
            "policy_blocked": self.routing_status == DISABLED,
            "fallback_behavior": self.fallback,
            "specificity": self.specificity,
            "domain_family": self.domain_family,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class RoutingIndex:
    records: tuple[RoutingRecord, ...]
    registry_sha256: str
    classification_sha256: str
    by_id: dict[str, RoutingRecord]

    def counts(self) -> dict[str, int]:
        out = {AUTO: 0, EXPLICIT: 0, NOT_AUTO: 0, DISABLED: 0}
        for rec in self.records:
            out[rec.routing_status] += 1
        return out


def load_routing_index(
    registry_path: Path | None = None,
    classification_path: Path | None = None,
) -> RoutingIndex:
    registry_path = registry_path or REGISTRY_PATH
    classification_path = classification_path or CLASSIFICATION_PATH
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    classification = json.loads(classification_path.read_text(encoding="utf-8"))
    workflows = registry["workflows"]
    class_by_id = {item["WORKFLOW-ID"]: item for item in classification["workflows"]}
    registry_ids = [item["WORKFLOW-ID"] for item in workflows]

    if len(registry_ids) != 48 or len(set(registry_ids)) != 48:
        raise RuntimeError(f"registry identity is not 48 unique records: {len(registry_ids)}")
    if set(registry_ids) != set(OVERLAY):
        missing = sorted(set(registry_ids) - set(OVERLAY))
        extra = sorted(set(OVERLAY) - set(registry_ids))
        raise RuntimeError(f"overlay/registry mismatch missing={missing} extra={extra}")
    if set(registry_ids) != set(class_by_id):
        raise RuntimeError("classification file does not cover the exact registry")

    records: list[RoutingRecord] = []
    for item in workflows:
        wid = item["WORKFLOW-ID"]
        overlay = OVERLAY[wid]
        klass = class_by_id[wid]
        source_support = klass["CLASSIFICATION"]
        if source_support == "PARTIALLY_SUPPORTED" and overlay["routing_status"] == AUTO:
            raise RuntimeError(f"{wid}: PARTIALLY_SUPPORTED must not be AUTO_ELIGIBLE")
        records.append(
            RoutingRecord(
                workflow_id=wid,
                title=item.get("TITLE") or "",
                trigger=item.get("TRIGGER") or "",
                intent=item.get("INTENT") or "",
                supported_domains=tuple(item.get("SUPPORTED-DOMAINS") or ()),
                required_inputs=tuple(item.get("REQUIRED-INPUTS") or ()),
                required_gates=tuple(item.get("REQUIRED-GATES") or ()),
                source_support=source_support,
                source_support_rule=klass.get("classification_rule") or "",
                mapped_source_ids=tuple(klass.get("mapped_current_source_ids") or ()),
                requires_official_source_class=bool(klass.get("requires_official_source_class")),
                routing_status=overlay["routing_status"],
                legal_domain=overlay["legal_domain"],
                matter_type=overlay["matter_type"],
                intent_action=overlay["intent_action"],
                procedural_posture=overlay["procedural_posture"],
                document_evidence_types=tuple(overlay.get("document_evidence_types") or ()),
                prerequisites=tuple(overlay.get("prerequisites") or ()),
                positive_tags=frozenset(overlay.get("positive_tags") or ()),
                positive_phrases=tuple(p.casefold() for p in overlay.get("positive_phrases") or ()),
                exclusion_tags=frozenset(overlay.get("exclusion_tags") or ()),
                domain_family=overlay["domain_family"],
                specificity=int(overlay["specificity"]),
                fallback=overlay["fallback"],
                reason=overlay["reason"],
                positive_fixture=overlay.get("positive_fixture"),
                negative_fixture=overlay.get("negative_fixture"),
            )
        )

    return RoutingIndex(
        records=tuple(records),
        registry_sha256=_sha256_file(registry_path),
        classification_sha256=_sha256_file(classification_path),
        by_id={rec.workflow_id: rec for rec in records},
    )
