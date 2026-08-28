from __future__ import annotations
from typing import Any

RECIPROCAL_NEGATION_PHRASES = (
    "هیچ شکایت متقابل", "هیچ شکایت متقابلی", "هیچ دعوای متقابل", "هیچ دعوای متقابلی", "شکایت متقابل مطرح نشده", "شکایت متقابلی مطرح نشده", "دعوای متقابل مطرح نشده", "دعوای متقابلی مطرح نشده",
    "شکایت متقابل نکرده", "دعوای متقابل نکرده", "متهم علیه شاکی شکایت نکرده",
    "no counterclaim", "no reciprocal complaint", "no cross-complaint",
)
RECIPROCAL_SIGNAL_PHRASES = (
    "شکایت متقابل", "دعوای متقابل", "متقابلاً", "متهم هم علیه شاکی", "متهم نیز علیه شاکی",
    "علیه شاکی شکایت", "هر دو طرف علیه یکدیگر", "دو طرف علیه یکدیگر", "طرفین علیه یکدیگر",
    "او هم شکایت", "طرف مقابل نیز شکایت", "counterclaim", "cross-complaint", "reciprocal complaint",
)
CLAIM_DIRECTIONS = {"MAIN", "RECIPROCAL", "PARALLEL", "ANCILLARY"}
RECIPROCAL_STATES = {"PRESENT", "ABSENT", "UNCERTAIN"}
RELATIONSHIP_TYPES = {"SAME_PROCEEDING", "SEPARATE_PROCEEDINGS", "MIXED", "UNKNOWN"}
CROSS_DIMENSIONS = (
    "contradictions", "shared_evidence", "admissions_self_incrimination", "duplicate_parallel_proceeding",
    "remedy_conflicts", "jurisdiction_interactions", "timeline_interactions", "burden_standard_interactions",
    "enforcement_interactions", "sequencing_dependencies", "decision_effect_interactions", "settlement_adr_interactions",
)
ALLOWED_CROSS_STATUS = {"ADDRESSED", "PENDING", "NONE_IDENTIFIED"}


def nonempty(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def reciprocal_signal(case_text: str) -> dict[str, Any]:
    folded = case_text.casefold()
    negative_matches = [p for p in RECIPROCAL_NEGATION_PHRASES if p.casefold() in folded]
    matches = [p for p in RECIPROCAL_SIGNAL_PHRASES if p.casefold() in folded]
    detected = bool(matches) and not bool(negative_matches)
    return {"detected": detected, "matches": matches if detected else [], "negated": bool(negative_matches), "negative_matches": negative_matches}


def graph_contract() -> dict[str, Any]:
    return {
        "party_registry_required": True,
        "proceeding_registry_required": True,
        "claim_registry_required": True,
        "defense_registry_required": True,
        "case_relationships_required": True,
        "reciprocal_claim_rule": "When reciprocal status is PRESENT, MAIN and RECIPROCAL claims plus defenses to both are mandatory. A detected reciprocal signal cannot be classified ABSENT.",
        "cross_proceeding_dimensions": list(CROSS_DIMENSIONS),
        "proceeding_graph_edge_required_when_multiple_proceedings": True,
    }


def validate_case_graph(analysis: dict[str, Any], signal: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    parties = analysis.get("party_registry")
    proceedings = analysis.get("proceeding_registry")
    claims = analysis.get("claim_registry")
    defenses = analysis.get("defense_registry")
    rel = analysis.get("case_relationships")
    cross = analysis.get("cross_proceeding_matrix")
    edges = analysis.get("proceeding_graph_edges")
    if not isinstance(parties, dict) or not parties:
        errors.append("PARTY_REGISTRY_MISSING"); parties = {}
    if not isinstance(proceedings, dict) or not proceedings:
        errors.append("PROCEEDING_REGISTRY_MISSING"); proceedings = {}
    if not isinstance(claims, dict) or not claims:
        errors.append("CLAIM_REGISTRY_MISSING"); claims = {}
    if not isinstance(defenses, dict) or not defenses:
        errors.append("DEFENSE_REGISTRY_MISSING"); defenses = {}
    for pid, item in parties.items():
        if not isinstance(item, dict) or not nonempty(item.get("role_label")) or not nonempty(item.get("identity_status")):
            errors.append(f"PARTY_RECORD_INVALID:{pid}")
    for prid, item in proceedings.items():
        if not isinstance(item, dict):
            errors.append(f"PROCEEDING_RECORD_INVALID:{prid}"); continue
        for field in ("proceeding_type", "forum_status", "stage", "jurisdiction", "status"):
            if not nonempty(item.get(field)): errors.append(f"PROCEEDING_FIELD_MISSING:{prid}:{field}")
        for field in ("party_ids", "claim_ids", "defense_ids"):
            if not isinstance(item.get(field), list): errors.append(f"PROCEEDING_LIST_MISSING:{prid}:{field}")
        for party_id in item.get("party_ids", []):
            if party_id not in parties: errors.append(f"PROCEEDING_UNKNOWN_PARTY:{prid}:{party_id}")
        for claim_id in item.get("claim_ids", []):
            if claim_id not in claims: errors.append(f"PROCEEDING_UNKNOWN_CLAIM:{prid}:{claim_id}")
        for defense_id in item.get("defense_ids", []):
            if defense_id not in defenses: errors.append(f"PROCEEDING_UNKNOWN_DEFENSE:{prid}:{defense_id}")
    for cid, item in claims.items():
        if not isinstance(item, dict):
            errors.append(f"CLAIM_RECORD_INVALID:{cid}"); continue
        prid = item.get("proceeding_id")
        if prid not in proceedings:
            errors.append(f"CLAIM_UNKNOWN_PROCEEDING:{cid}:{prid}")
        elif cid not in proceedings[prid].get("claim_ids", []):
            errors.append(f"CLAIM_NOT_BOUND_TO_PROCEEDING:{cid}:{prid}")
        claimant = item.get("asserted_by_party_id")
        against = item.get("against_party_ids")
        if claimant not in parties: errors.append(f"CLAIM_UNKNOWN_CLAIMANT:{cid}:{claimant}")
        if not isinstance(against, list) or not against:
            errors.append(f"CLAIM_AGAINST_MISSING:{cid}")
            against = []
        for party_id in against:
            if party_id not in parties: errors.append(f"CLAIM_UNKNOWN_RESPONDENT:{cid}:{party_id}")
        if claimant in against: errors.append(f"CLAIM_SELF_DIRECTED:{cid}")
        if item.get("direction") not in CLAIM_DIRECTIONS: errors.append(f"CLAIM_BAD_DIRECTION:{cid}")
        for field in ("claim_type", "legal_characterization", "facts", "elements", "evidence", "burden", "remedies", "currentness", "source_gaps", "status"):
            if not nonempty(item.get(field)): errors.append(f"CLAIM_FIELD_MISSING:{cid}:{field}")
    for did, item in defenses.items():
        if not isinstance(item, dict):
            errors.append(f"DEFENSE_RECORD_INVALID:{did}"); continue
        prid = item.get("proceeding_id")
        if prid not in proceedings:
            errors.append(f"DEFENSE_UNKNOWN_PROCEEDING:{did}")
        elif did not in proceedings[prid].get("defense_ids", []):
            errors.append(f"DEFENSE_NOT_BOUND_TO_PROCEEDING:{did}:{prid}")
        responding = item.get("responding_party_id")
        if responding not in parties: errors.append(f"DEFENSE_UNKNOWN_PARTY:{did}:{responding}")
        targets = item.get("against_claim_ids")
        if not isinstance(targets, list) or not targets:
            errors.append(f"DEFENSE_TARGET_MISSING:{did}"); targets = []
        for cid in targets:
            if cid not in claims:
                errors.append(f"DEFENSE_UNKNOWN_CLAIM:{did}:{cid}")
            elif responding not in claims[cid].get("against_party_ids", []):
                errors.append(f"DEFENSE_ROLE_MISMATCH:{did}:{cid}")
        for field in ("theory", "facts", "evidence", "burden_or_threshold", "requested_effect", "currentness", "source_gaps"):
            if not nonempty(item.get(field)): errors.append(f"DEFENSE_FIELD_MISSING:{did}:{field}")
    if not isinstance(rel, dict):
        errors.append("CASE_RELATIONSHIPS_MISSING"); rel = {}
    state = rel.get("reciprocal_claim_assessment")
    if state not in RECIPROCAL_STATES: errors.append("RECIPROCAL_ASSESSMENT_INVALID")
    if not nonempty(rel.get("reason")): errors.append("RECIPROCAL_REASON_MISSING")
    if rel.get("relationship_type") not in RELATIONSHIP_TYPES: errors.append("RELATIONSHIP_TYPE_INVALID")
    if signal.get("detected") and state == "ABSENT": errors.append("RECIPROCAL_SIGNAL_CONTRADICTED")
    main_ids = rel.get("main_claim_ids") if isinstance(rel.get("main_claim_ids"), list) else []
    rec_ids = rel.get("reciprocal_claim_ids") if isinstance(rel.get("reciprocal_claim_ids"), list) else []
    parallel_ids = rel.get("parallel_claim_ids") if isinstance(rel.get("parallel_claim_ids"), list) else []
    for label, ids in (("MAIN", main_ids), ("RECIPROCAL", rec_ids), ("PARALLEL", parallel_ids)):
        for cid in ids:
            if cid not in claims: errors.append(f"RELATIONSHIP_UNKNOWN_CLAIM:{label}:{cid}")
            elif claims[cid].get("direction") != label: errors.append(f"RELATIONSHIP_DIRECTION_MISMATCH:{label}:{cid}")
    all_main = {cid for cid,item in claims.items() if isinstance(item,dict) and item.get("direction") == "MAIN"}
    all_rec = {cid for cid,item in claims.items() if isinstance(item,dict) and item.get("direction") == "RECIPROCAL"}
    all_parallel = {cid for cid,item in claims.items() if isinstance(item,dict) and item.get("direction") == "PARALLEL"}
    if set(main_ids) != all_main: errors.append("MAIN_CLAIM_INVENTORY_MISMATCH")
    if set(rec_ids) != all_rec: errors.append("RECIPROCAL_CLAIM_INVENTORY_MISMATCH")
    if set(parallel_ids) != all_parallel: errors.append("PARALLEL_CLAIM_INVENTORY_MISMATCH")
    if not main_ids: errors.append("MAIN_CLAIM_MISSING")
    reciprocal_required = state == "PRESENT" or (state == "UNCERTAIN" and bool(signal.get("detected")))
    if state == "ABSENT" and rec_ids: errors.append("RECIPROCAL_ABSENT_WITH_CLAIMS")
    if reciprocal_required and not rec_ids: errors.append("RECIPROCAL_CLAIM_MISSING")
    if reciprocal_required and main_ids and rec_ids:
        reversal = any(
            claims.get(rid, {}).get("asserted_by_party_id") in claims.get(mid, {}).get("against_party_ids", [])
            and claims.get(mid, {}).get("asserted_by_party_id") in claims.get(rid, {}).get("against_party_ids", [])
            for mid in main_ids for rid in rec_ids
        )
        if not reversal: errors.append("RECIPROCAL_ROLE_REVERSAL_MISSING")
    main_defended = {cid: False for cid in main_ids}
    rec_defended = {cid: False for cid in rec_ids}
    for item in defenses.values():
        if not isinstance(item, dict): continue
        for cid in item.get("against_claim_ids", []):
            if cid in main_defended: main_defended[cid] = True
            if cid in rec_defended: rec_defended[cid] = True
    for cid, ok in main_defended.items():
        if not ok: errors.append(f"DEFENSE_TO_MAIN_MISSING:{cid}")
    if reciprocal_required:
        for cid, ok in rec_defended.items():
            if not ok: errors.append(f"DEFENSE_TO_RECIPROCAL_MISSING:{cid}")
    if not isinstance(cross, dict):
        errors.append("CROSS_PROCEEDING_MATRIX_MISSING"); cross = {}
    for dim in CROSS_DIMENSIONS:
        item = cross.get(dim)
        if not isinstance(item, dict):
            errors.append(f"CROSS_DIMENSION_MISSING:{dim}"); continue
        if item.get("status") not in ALLOWED_CROSS_STATUS: errors.append(f"CROSS_DIMENSION_BAD_STATUS:{dim}")
        if not nonempty(item.get("analysis")): errors.append(f"CROSS_DIMENSION_ANALYSIS_MISSING:{dim}")
    if len(proceedings) > 1:
        if not isinstance(edges, list) or not edges:
            errors.append("PROCEEDING_GRAPH_EDGES_MISSING")
        else:
            touched: set[str] = set()
            for index, edge in enumerate(edges):
                if not isinstance(edge, dict):
                    errors.append(f"PROCEEDING_EDGE_INVALID:{index}"); continue
                f = edge.get("from_proceeding_id"); t = edge.get("to_proceeding_id")
                if f not in proceedings or t not in proceedings: errors.append(f"PROCEEDING_EDGE_UNKNOWN_NODE:{index}")
                else: touched.update((f,t))
                if not nonempty(edge.get("relation")) or not nonempty(edge.get("analysis")):
                    errors.append(f"PROCEEDING_EDGE_FIELDS_MISSING:{index}")
            if set(proceedings) - touched: errors.append("PROCEEDING_GRAPH_DISCONNECTED")
    return errors

def required_source_families(overlay: dict[str, Any], coverage_ids: list[str]) -> list[dict[str, Any]]:
    selected = set(coverage_ids)
    out = []
    for item in overlay.get("source_families", []):
        if selected.intersection(item.get("coverage_ids", [])):
            out.append(item)
    return out


def validate_source_family_usage(required: list[dict[str, Any]], usage: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(usage, dict): usage = {}
    for fam in required:
        fid = fam["family_id"]
        item = usage.get(fid)
        if not isinstance(item, dict): errors.append(f"SOURCE_FAMILY_USAGE_MISSING:{fid}"); continue
        status = item.get("status")
        if not nonempty(item.get("notes")): errors.append(f"SOURCE_FAMILY_NOTES_MISSING:{fid}")
        adapter_state = fam.get("adapter_state")
        identity = fam.get("identity_status")
        if adapter_state == "MISSING_ADAPTER":
            if status not in {"MISSING_ADAPTER", "UNVERIFIED"}: errors.append(f"SOURCE_FAMILY_STATUS_INVALID:{fid}:{status}")
        elif adapter_state == "MAPPED_PENDING":
            if status not in {"PENDING_LIVE", "UNVERIFIED"}: errors.append(f"SOURCE_FAMILY_STATUS_INVALID:{fid}:{status}")
        else:
            errors.append(f"SOURCE_FAMILY_CONFIG_INVALID:{fid}")
        if identity == "UNVERIFIED" and status == "PENDING_LIVE": errors.append(f"SOURCE_FAMILY_IDENTITY_UNVERIFIED:{fid}")
    return errors