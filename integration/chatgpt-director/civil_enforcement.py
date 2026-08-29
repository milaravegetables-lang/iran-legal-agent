from __future__ import annotations
from typing import Any

PROTOCOL = "civil-enforcement-specialist/1"
COVERAGE_ID = "EN-001"
PREFLIGHT_WORKFLOW_ID = "WF-ENFORCEMENT-PREFLIGHT"
ALLOWED_TOPIC_STATUS = {"ADDRESSED", "PENDING", "NOT_APPLICABLE"}
ACTIVE_CURRENTNESS = "PENDING_OFFICIAL"
INACTIVE_CURRENTNESS = "NOT_APPLICABLE"
OVERALL_STATUS = "STRUCTURALLY_REVIEWED_PENDING_OFFICIAL"

TOPICS = (
    "enforceable_title_or_judgment",
    "finality_and_enforceability",
    "writ_and_service",
    "execution_unit_and_route",
    "creditor_and_debtor_identity",
    "enforceable_obligation",
    "voluntary_performance_and_payment_state",
    "asset_discovery",
    "accounts_wages_and_receivables",
    "seizure_and_attachment",
    "exempt_assets",
    "third_party_rights",
    "priority_and_security",
    "valuation_and_appraisal",
    "auction_and_sale",
    "execution_objections",
    "stay_and_suspension",
    "collectability",
    "enforcement_barriers",
    "insolvency_installment_interaction",
    "closure_and_completion",
)

FOUNDATIONAL_TOPICS = {
    "enforceable_title_or_judgment",
    "finality_and_enforceability",
    "writ_and_service",
    "execution_unit_and_route",
    "creditor_and_debtor_identity",
    "enforceable_obligation",
}


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _exact_unique_ids(value: Any, registry: dict[str, Any], code: str, errors: list[str], require_nonempty: bool = False) -> list[str]:
    if not isinstance(value, list):
        errors.append(code + ":LIST_REQUIRED")
        return []
    out: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item:
            errors.append(code + ":ID_INVALID")
            continue
        if item not in registry:
            errors.append(code + ":UNKNOWN:" + item)
            continue
        out.append(item)
    if len(out) != len(set(out)):
        errors.append(code + ":DUPLICATE")
    if require_nonempty and not out:
        errors.append(code + ":EMPTY")
    return out


def civil_enforcement_contract() -> dict[str, Any]:
    return {
        "protocol": PROTOCOL,
        "activation_coverage_id": COVERAGE_ID,
        "required_preflight_workflow_id": PREFLIGHT_WORKFLOW_ID,
        "topic_ids": list(TOPICS),
        "foundational_topic_ids": sorted(FOUNDATIONAL_TOPICS),
        "topic_statuses": sorted(ALLOWED_TOPIC_STATUS),
        "active_topic_currentness": ACTIVE_CURRENTNESS,
        "current_official_verification_allowed": False,
        "semantic_binding_required": True,
        "topic_element_binding_required": True,
        "cross_topic_element_reuse_forbidden": True,
        "semantic_element_topic_marker": "specialist_topic",
        "claim_and_proceeding_binding_required": True,
        "overall_status": OVERALL_STATUS,
    }


def _reachable_from_elements(semantic: dict[str, Any], element_ids: list[str]) -> tuple[set[str], set[str], set[str]]:
    elements = semantic.get("elements") if isinstance(semantic.get("elements"), dict) else {}
    facts = semantic.get("facts") if isinstance(semantic.get("facts"), dict) else {}
    fact_ids: set[str] = set()
    authority_ids: set[str] = set()
    evidence_ids: set[str] = set()
    for element_id in element_ids:
        element = elements.get(element_id)
        if not isinstance(element, dict):
            continue
        for fact_id in element.get("fact_ids", []):
            if isinstance(fact_id, str) and fact_id in facts:
                fact_ids.add(fact_id)
                fact = facts[fact_id]
                if isinstance(fact, dict):
                    for field in ("supporting_evidence_ids", "contradicting_evidence_ids"):
                        for evidence_id in fact.get(field, []):
                            if isinstance(evidence_id, str):
                                evidence_ids.add(evidence_id)
        for authority_id in element.get("authority_ids", []):
            if isinstance(authority_id, str):
                authority_ids.add(authority_id)
    return fact_ids, evidence_ids, authority_ids


def validate_civil_enforcement(analysis: dict[str, Any], plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    coverage = analysis.get("coverage_screen") if isinstance(analysis.get("coverage_screen"), dict) else {}
    civil_selection = coverage.get(COVERAGE_ID)
    active = isinstance(civil_selection, dict) and civil_selection.get("disposition") in {"APPLICABLE", "UNCERTAIN"}
    profile = analysis.get("civil_enforcement")
    if not active:
        if profile is not None:
            errors.append("CIVIL_ENFORCEMENT_UNEXPECTED_WITHOUT_EN001")
        return errors

    workflows = analysis.get("workflow_screen") if isinstance(analysis.get("workflow_screen"), dict) else {}
    preflight = workflows.get(PREFLIGHT_WORKFLOW_ID)
    if not isinstance(preflight, dict) or preflight.get("disposition") not in {"APPLICABLE", "UNCERTAIN"}:
        errors.append("CIVIL_ENFORCEMENT_PREFLIGHT_WORKFLOW_REQUIRED")

    if not isinstance(profile, dict):
        errors.append("CIVIL_ENFORCEMENT_PROFILE_MISSING")
        return errors
    if profile.get("protocol") != PROTOCOL:
        errors.append("CIVIL_ENFORCEMENT_PROTOCOL_INVALID")
    if profile.get("plan_hash") != plan.get("plan_hash"):
        errors.append("CIVIL_ENFORCEMENT_PLAN_HASH_MISMATCH")
    if profile.get("coverage_id") != COVERAGE_ID:
        errors.append("CIVIL_ENFORCEMENT_COVERAGE_ID_INVALID")
    if profile.get("overall_status") != OVERALL_STATUS:
        errors.append("CIVIL_ENFORCEMENT_OVERALL_STATUS_INVALID")
    if not _nonempty(profile.get("overall_analysis")):
        errors.append("CIVIL_ENFORCEMENT_OVERALL_ANALYSIS_MISSING")
    if not _nonempty(profile.get("safe_next_step")):
        errors.append("CIVIL_ENFORCEMENT_SAFE_NEXT_STEP_MISSING")

    claims = analysis.get("claim_registry") if isinstance(analysis.get("claim_registry"), dict) else {}
    proceedings = analysis.get("proceeding_registry") if isinstance(analysis.get("proceeding_registry"), dict) else {}
    parties = analysis.get("party_registry") if isinstance(analysis.get("party_registry"), dict) else {}
    semantic = analysis.get("semantic_graph_v2") if isinstance(analysis.get("semantic_graph_v2"), dict) else {}
    semantic_elements = semantic.get("elements") if isinstance(semantic.get("elements"), dict) else {}
    semantic_claim_elements = semantic.get("claim_elements") if isinstance(semantic.get("claim_elements"), dict) else {}
    semantic_facts = semantic.get("facts") if isinstance(semantic.get("facts"), dict) else {}
    semantic_evidence = semantic.get("evidence") if isinstance(semantic.get("evidence"), dict) else {}
    semantic_authorities = semantic.get("authorities") if isinstance(semantic.get("authorities"), dict) else {}

    claim_ids = _exact_unique_ids(profile.get("claim_ids"), claims, "CIVIL_ENFORCEMENT_CLAIM_IDS", errors, True)
    proceeding_ids = _exact_unique_ids(profile.get("proceeding_ids"), proceedings, "CIVIL_ENFORCEMENT_PROCEEDING_IDS", errors, True)
    party_ids = _exact_unique_ids(profile.get("party_ids"), parties, "CIVIL_ENFORCEMENT_PARTY_IDS", errors, True)

    required_proceedings: set[str] = set()
    required_parties: set[str] = set()
    for claim_id in claim_ids:
        claim = claims.get(claim_id)
        if not isinstance(claim, dict):
            continue
        proceeding_id = claim.get("proceeding_id")
        if isinstance(proceeding_id, str):
            required_proceedings.add(proceeding_id)
        claimant = claim.get("asserted_by_party_id")
        if isinstance(claimant, str):
            required_parties.add(claimant)
        against = claim.get("against_party_ids")
        if isinstance(against, list):
            required_parties.update(x for x in against if isinstance(x, str))
    if not required_proceedings.issubset(set(proceeding_ids)):
        errors.append("CIVIL_ENFORCEMENT_PROCEEDING_BINDING_INCOMPLETE")
    if not required_parties.issubset(set(party_ids)):
        errors.append("CIVIL_ENFORCEMENT_PARTY_BINDING_INCOMPLETE")

    topic_records = profile.get("topic_records")
    if not isinstance(topic_records, dict):
        errors.append("CIVIL_ENFORCEMENT_TOPIC_RECORDS_MISSING")
        topic_records = {}
    expected_topics = set(TOPICS)
    actual_topics = set(topic_records)
    for topic_id in sorted(expected_topics - actual_topics):
        errors.append("CIVIL_ENFORCEMENT_TOPIC_MISSING:" + topic_id)
    for topic_id in sorted(actual_topics - expected_topics):
        errors.append("CIVIL_ENFORCEMENT_TOPIC_EXTRA:" + topic_id)

    element_topic_owner: dict[str, str] = {}
    for topic_id in TOPICS:
        item = topic_records.get(topic_id)
        if not isinstance(item, dict):
            continue
        status = item.get("status")
        if status not in ALLOWED_TOPIC_STATUS:
            errors.append("CIVIL_ENFORCEMENT_TOPIC_STATUS_INVALID:" + topic_id)
            continue
        if not _nonempty(item.get("analysis")):
            errors.append("CIVIL_ENFORCEMENT_TOPIC_ANALYSIS_MISSING:" + topic_id)
        if topic_id in FOUNDATIONAL_TOPICS and status == "NOT_APPLICABLE":
            errors.append("CIVIL_ENFORCEMENT_FOUNDATION_NOT_APPLICABLE:" + topic_id)

        topic_claim_ids = _exact_unique_ids(
            item.get("claim_ids"), claims, "CIVIL_ENFORCEMENT_TOPIC_CLAIMS:" + topic_id, errors, status != "NOT_APPLICABLE"
        )
        topic_element_ids = _exact_unique_ids(
            item.get("element_ids"), semantic_elements, "CIVIL_ENFORCEMENT_TOPIC_ELEMENTS:" + topic_id, errors, status != "NOT_APPLICABLE"
        )
        topic_fact_ids = _exact_unique_ids(
            item.get("fact_ids"), semantic_facts, "CIVIL_ENFORCEMENT_TOPIC_FACTS:" + topic_id, errors
        )
        topic_evidence_ids = _exact_unique_ids(
            item.get("evidence_ids"), semantic_evidence, "CIVIL_ENFORCEMENT_TOPIC_EVIDENCE:" + topic_id, errors
        )
        topic_authority_ids = _exact_unique_ids(
            item.get("authority_ids"), semantic_authorities, "CIVIL_ENFORCEMENT_TOPIC_AUTHORITIES:" + topic_id, errors
        )
        if not set(topic_claim_ids).issubset(set(claim_ids)):
            errors.append("CIVIL_ENFORCEMENT_TOPIC_CLAIM_OUTSIDE_PROFILE:" + topic_id)
        for element_id in topic_element_ids:
            element = semantic_elements.get(element_id)
            if not isinstance(element, dict):
                continue
            claim_id = element.get("claim_id")
            if claim_id not in topic_claim_ids or element_id not in semantic_claim_elements.get(claim_id, []):
                errors.append("CIVIL_ENFORCEMENT_TOPIC_ELEMENT_OUTSIDE_CLAIMS:" + topic_id + ":" + element_id)
            if element.get("specialist_topic") != topic_id:
                errors.append("CIVIL_ENFORCEMENT_TOPIC_ELEMENT_TOPIC_MISMATCH:" + topic_id + ":" + element_id)
            prior_topic = element_topic_owner.get(element_id)
            if prior_topic is not None and prior_topic != topic_id:
                errors.append("CIVIL_ENFORCEMENT_ELEMENT_REUSED_ACROSS_TOPICS:" + element_id + ":" + prior_topic + ":" + topic_id)
            else:
                element_topic_owner[element_id] = topic_id

        if status == "NOT_APPLICABLE":
            if topic_claim_ids or topic_element_ids or topic_fact_ids or topic_evidence_ids or topic_authority_ids:
                errors.append("CIVIL_ENFORCEMENT_NOT_APPLICABLE_HAS_BINDINGS:" + topic_id)
            if item.get("currentness_status") != INACTIVE_CURRENTNESS:
                errors.append("CIVIL_ENFORCEMENT_NOT_APPLICABLE_CURRENTNESS_INVALID:" + topic_id)
            continue

        if item.get("currentness_status") != ACTIVE_CURRENTNESS:
            errors.append("CIVIL_ENFORCEMENT_CURRENT_OFFICIAL_PROMOTION_FORBIDDEN:" + topic_id)
        if status == "PENDING" and not _nonempty(item.get("blocking_gap")):
            errors.append("CIVIL_ENFORCEMENT_PENDING_GAP_MISSING:" + topic_id)
        if not (topic_fact_ids or topic_evidence_ids or topic_authority_ids):
            errors.append("CIVIL_ENFORCEMENT_TOPIC_SEMANTIC_BINDING_MISSING:" + topic_id)

        reachable_facts, reachable_evidence, reachable_authorities = _reachable_from_elements(semantic, topic_element_ids)
        for fact_id in topic_fact_ids:
            if fact_id not in reachable_facts:
                errors.append("CIVIL_ENFORCEMENT_TOPIC_FACT_UNREACHABLE:" + topic_id + ":" + fact_id)
        for evidence_id in topic_evidence_ids:
            if evidence_id not in reachable_evidence:
                errors.append("CIVIL_ENFORCEMENT_TOPIC_EVIDENCE_UNREACHABLE:" + topic_id + ":" + evidence_id)
        for authority_id in topic_authority_ids:
            if authority_id not in reachable_authorities:
                errors.append("CIVIL_ENFORCEMENT_TOPIC_AUTHORITY_UNREACHABLE:" + topic_id + ":" + authority_id)

    return errors
