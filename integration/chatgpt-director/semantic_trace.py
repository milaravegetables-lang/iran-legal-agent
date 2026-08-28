from __future__ import annotations

import hashlib
import json
from typing import Any

ELEMENT_ASSESSMENTS = {"SATISFIED", "PARTIALLY_SUPPORTED", "CONTRADICTED", "UNSUPPORTED", "UNRESOLVED"}
FACT_KINDS = {"FACT", "ALLEGATION", "INFERENCE", "NEGATIVE_FINDING"}
FACT_STATUSES = {"ESTABLISHED", "DISPUTED", "CONTRADICTED", "UNSUPPORTED", "UNRESOLVED"}
EVIDENCE_TYPES = {"CASE_TEXT", "LOCAL_SNAPSHOT_UNIT", "ARCHIVED_DOCUMENT", "WITNESS_STATEMENT", "EXPERT_REPORT", "OFFICIAL_RECORD", "OTHER"}
EVIDENCE_RELIABILITY = {"VERIFIED", "DISPUTED", "UNVERIFIED"}
AUTHORITY_TYPES = {"PROJECT_SOURCE", "OFFICIAL_CURRENT", "CASE_LAW", "REGULATION", "PENDING_CURRENT"}
CURRENTNESS_STATES = {"VERIFIED_CURRENT", "PENDING_CURRENT_VERIFICATION", "HISTORICAL_ONLY", "NOT_APPLICABLE"}
EDGE_RELATIONS = {"CLAIM_HAS_ELEMENT", "ELEMENT_HAS_FACT", "ELEMENT_GOVERNED_BY_AUTHORITY", "FACT_SUPPORTED_BY_EVIDENCE", "FACT_CONTRADICTED_BY_EVIDENCE"}


def nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def _safe_ids(value: Any, errors: list[str], code: str, require_nonempty: bool = False) -> list[str]:
    if not isinstance(value, list):
        errors.append(code); return []
    out=[]
    for item in value:
        if not isinstance(item,str) or not item.strip(): errors.append(code)
        else: out.append(item)
    if require_nonempty and not out: errors.append(code)
    return out

def _anchor_fingerprint(evidence_type: str, anchor: Any) -> str | None:
    if not isinstance(anchor,dict): return None
    if evidence_type == "CASE_TEXT": keys=("case_sha256","start","end","span_sha256")
    elif evidence_type == "LOCAL_SNAPSHOT_UNIT": keys=("relative_path","snapshot_id","unit_sha256","start","end")
    elif evidence_type == "ARCHIVED_DOCUMENT": keys=("case_id","document_sha256","locator")
    else: keys=tuple(sorted(anchor))
    payload=[evidence_type]+[[k,anchor.get(k)] for k in keys]
    return hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()


def semantic_trace_contract() -> dict[str, Any]:
    return {
        "claim_element_map_required": True,
        "element_registry_required": True,
        "fact_registry_required": True,
        "evidence_registry_required": True,
        "authority_registry_required": True,
        "semantic_edges_required": True,
        "element_assessments": sorted(ELEMENT_ASSESSMENTS),
        "fact_kinds": sorted(FACT_KINDS),
        "fact_statuses": sorted(FACT_STATUSES),
        "evidence_types": sorted(EVIDENCE_TYPES),
        "currentness_states": sorted(CURRENTNESS_STATES),
        "completeness_is_not_strength": True,
    }


def _case_text_anchor_errors(eid: str, anchor: Any, analysis: dict[str, Any], plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(anchor, dict): return [f"EVIDENCE_ANCHOR_MISSING:{eid}"]
    text = analysis.get("case_text", "")
    start, end = anchor.get("start"), anchor.get("end")
    if anchor.get("case_sha256") != plan.get("case_sha256"): errors.append(f"EVIDENCE_CASE_HASH_MISMATCH:{eid}")
    if not isinstance(start, int) or not isinstance(end, int) or start < 0 or end <= start or end > len(text):
        errors.append(f"EVIDENCE_CASE_RANGE_INVALID:{eid}"); return errors
    if anchor.get("span_sha256") != _sha(text[start:end]): errors.append(f"EVIDENCE_CASE_SPAN_HASH_MISMATCH:{eid}")
    return errors


def _local_unit_anchor_errors(eid: str, anchor: Any, analysis: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(anchor, dict): return [f"EVIDENCE_ANCHOR_MISSING:{eid}"]
    rp = anchor.get("relative_path")
    pre = analysis.get("local_case_preflight", {})
    screen = pre.get("inbox_screen", {}).get(rp) if isinstance(pre, dict) else None
    if not isinstance(screen, dict): return [f"EVIDENCE_LOCAL_SCREEN_MISSING:{eid}:{rp}"]
    if screen.get("disposition") != "RELEVANT": errors.append(f"EVIDENCE_LOCAL_SCREEN_NOT_RELEVANT:{eid}:{rp}")
    if anchor.get("snapshot_id") != screen.get("snapshot_id") or anchor.get("retrieval_id") != screen.get("retrieval_id"):
        errors.append(f"EVIDENCE_LOCAL_RETRIEVAL_MISMATCH:{eid}")
    key = anchor.get("assessment_key")
    assessment = screen.get("unit_assessments", {}).get(key) if isinstance(screen.get("unit_assessments"), dict) else None
    if not isinstance(assessment, dict): return errors + [f"EVIDENCE_LOCAL_UNIT_MISSING:{eid}:{key}"]
    if assessment.get("disposition") != "RELEVANT": errors.append(f"EVIDENCE_LOCAL_UNIT_NOT_RELEVANT:{eid}:{key}")
    for field in ("unit_sha256", "start", "end"):
        if anchor.get(field) != assessment.get(field): errors.append(f"EVIDENCE_LOCAL_UNIT_BINDING_MISMATCH:{eid}:{field}")
    return errors


def _archived_document_anchor_errors(eid: str, anchor: Any, plan: dict[str, Any], analysis: dict[str, Any]) -> list[str]:
    if not isinstance(anchor, dict): return [f"EVIDENCE_ANCHOR_MISSING:{eid}"]
    cid, digest = anchor.get("case_id"), anchor.get("document_sha256")
    cases = {x.get("case_id"): x for x in plan.get("local_case_inventory", {}).get("case_archives", []) if isinstance(x, dict)}
    case = cases.get(cid); errors=[]
    if not case: return [f"EVIDENCE_ARCHIVED_CASE_UNKNOWN:{eid}:{cid}"]
    hashes = {x.get("sha256") for x in case.get("documents", []) if isinstance(x, dict)}
    if digest not in hashes: errors.append(f"EVIDENCE_ARCHIVED_DOCUMENT_HASH_UNKNOWN:{eid}")
    if not nonempty(anchor.get("locator")): errors.append(f"EVIDENCE_ARCHIVED_DOCUMENT_LOCATOR_MISSING:{eid}")
    pre=analysis.get("local_case_preflight") if isinstance(analysis.get("local_case_preflight"),dict) else {}
    relevant=pre.get("relevant_case_ids") if isinstance(pre.get("relevant_case_ids"),list) else []
    reads=pre.get("archive_case_reads") if isinstance(pre.get("archive_case_reads"),dict) else {}
    read=reads.get(cid)
    if cid not in relevant or not isinstance(read,dict): errors.append(f"EVIDENCE_ARCHIVED_CASE_NOT_READ:{eid}:{cid}")
    elif read.get("case_json_sha256")!=case.get("case_json",{}).get("sha256") or read.get("case_md_sha256")!=case.get("case_md",{}).get("sha256"):
        errors.append(f"EVIDENCE_ARCHIVED_CASE_READ_HASH_MISMATCH:{eid}:{cid}")
    return errors


def _expected_edges(claim_map: dict[str, list[str]], elements: dict[str, Any], facts: dict[str, Any]) -> set[tuple[str, str, str, str, str]]:
    expected: set[tuple[str, str, str, str, str]] = set()
    for cid, eids in claim_map.items():
        for eid in eids: expected.add(("CLAIM", cid, "CLAIM_HAS_ELEMENT", "ELEMENT", eid))
    for eid, item in elements.items():
        if not isinstance(item, dict): continue
        for fid in item.get("fact_ids", []) if isinstance(item.get("fact_ids"), list) else []: expected.add(("ELEMENT", eid, "ELEMENT_HAS_FACT", "FACT", fid))
        for aid in item.get("authority_ids", []) if isinstance(item.get("authority_ids"), list) else []: expected.add(("ELEMENT", eid, "ELEMENT_GOVERNED_BY_AUTHORITY", "AUTHORITY", aid))
    for fid, item in facts.items():
        if not isinstance(item, dict): continue
        for evid in item.get("supporting_evidence_ids", []) if isinstance(item.get("supporting_evidence_ids"), list) else []: expected.add(("FACT", fid, "FACT_SUPPORTED_BY_EVIDENCE", "EVIDENCE", evid))
        for evid in item.get("contradicting_evidence_ids", []) if isinstance(item.get("contradicting_evidence_ids"), list) else []: expected.add(("FACT", fid, "FACT_CONTRADICTED_BY_EVIDENCE", "EVIDENCE", evid))
    return expected


def validate_semantic_trace(analysis: dict[str, Any], plan: dict[str, Any], trusted_source_records: dict[str, dict[str, Any]] | None = None) -> list[str]:
    errors: list[str] = []
    trusted_source_records = trusted_source_records or {}
    claims = analysis.get("claim_registry") if isinstance(analysis.get("claim_registry"), dict) else {}
    claim_map = analysis.get("claim_element_map")
    elements = analysis.get("element_registry")
    facts = analysis.get("fact_registry")
    evidence = analysis.get("evidence_registry")
    authorities = analysis.get("authority_registry")
    edges = analysis.get("semantic_edges")
    if not isinstance(claim_map, dict): errors.append("SEMANTIC_CLAIM_ELEMENT_MAP_MISSING"); claim_map = {}
    if not isinstance(elements, dict) or not elements: errors.append("SEMANTIC_ELEMENT_REGISTRY_MISSING"); elements = {}
    if not isinstance(facts, dict) or not facts: errors.append("SEMANTIC_FACT_REGISTRY_MISSING"); facts = {}
    if not isinstance(evidence, dict): errors.append("SEMANTIC_EVIDENCE_REGISTRY_MISSING"); evidence = {}
    if not isinstance(authorities, dict) or not authorities: errors.append("SEMANTIC_AUTHORITY_REGISTRY_MISSING"); authorities = {}
    if not isinstance(edges, list): errors.append("SEMANTIC_EDGES_MISSING"); edges = []
    if set(claim_map) != set(claims):
        for cid in sorted(set(claims) - set(claim_map)): errors.append(f"SEMANTIC_CLAIM_UNTRACED:{cid}")
        for cid in sorted(set(claim_map) - set(claims)): errors.append(f"SEMANTIC_UNKNOWN_CLAIM:{cid}")
    for cid, raw_eids in claim_map.items():
        eids=_safe_ids(raw_eids,errors,f"SEMANTIC_CLAIM_ELEMENTS_TYPE_INVALID:{cid}",require_nonempty=True)
        claim_map[cid]=eids
        if not eids: errors.append(f"SEMANTIC_CLAIM_ELEMENTS_MISSING:{cid}"); continue
        if len(eids) != len(set(eids)): errors.append(f"SEMANTIC_CLAIM_ELEMENTS_DUPLICATE:{cid}")
        for eid in eids:
            if eid not in elements: errors.append(f"SEMANTIC_CLAIM_UNKNOWN_ELEMENT:{cid}:{eid}")
    for eid, item in elements.items():
        if not isinstance(item, dict): errors.append(f"SEMANTIC_ELEMENT_RECORD_INVALID:{eid}"); continue
        cid = item.get("claim_id")
        if cid not in claims: errors.append(f"SEMANTIC_ELEMENT_UNKNOWN_CLAIM:{eid}:{cid}")
        elif eid not in claim_map.get(cid, []): errors.append(f"SEMANTIC_ELEMENT_CLAIM_MAP_MISMATCH:{eid}:{cid}")
        if not nonempty(item.get("label")): errors.append(f"SEMANTIC_ELEMENT_LABEL_MISSING:{eid}")
        if item.get("assessment") not in ELEMENT_ASSESSMENTS: errors.append(f"SEMANTIC_ELEMENT_ASSESSMENT_INVALID:{eid}")
        if not nonempty(item.get("analysis")): errors.append(f"SEMANTIC_ELEMENT_ANALYSIS_MISSING:{eid}")
        fids=_safe_ids(item.get("fact_ids"),errors,f"SEMANTIC_ELEMENT_FACT_IDS_INVALID:{eid}",require_nonempty=True)
        aids=_safe_ids(item.get("authority_ids"),errors,f"SEMANTIC_ELEMENT_AUTHORITY_IDS_INVALID:{eid}",require_nonempty=True)
        if not fids: errors.append(f"SEMANTIC_ELEMENT_FACTS_MISSING:{eid}")
        if not aids: errors.append(f"SEMANTIC_ELEMENT_AUTHORITIES_MISSING:{eid}")
        item["fact_ids"]=fids; item["authority_ids"]=aids
        for fid in fids:
            if fid not in facts: errors.append(f"SEMANTIC_ELEMENT_UNKNOWN_FACT:{eid}:{fid}")
        for aid in aids:
            if aid not in authorities: errors.append(f"SEMANTIC_ELEMENT_UNKNOWN_AUTHORITY:{eid}:{aid}")
        statuses = [facts[fid].get("status") for fid in fids if fid in facts and isinstance(facts[fid], dict)]
        ass = item.get("assessment")
        if ass in {"SATISFIED", "PARTIALLY_SUPPORTED"} and not any(x in {"ESTABLISHED", "DISPUTED"} for x in statuses): errors.append(f"SEMANTIC_ELEMENT_SUPPORT_STATE_MISMATCH:{eid}")
        if ass == "CONTRADICTED" and not any(x in {"CONTRADICTED", "DISPUTED"} for x in statuses): errors.append(f"SEMANTIC_ELEMENT_CONTRADICTION_STATE_MISMATCH:{eid}")
        if ass == "UNSUPPORTED" and not any(x in {"UNSUPPORTED", "UNRESOLVED"} for x in statuses): errors.append(f"SEMANTIC_ELEMENT_UNSUPPORTED_STATE_MISMATCH:{eid}")
    expected_fact_elements: dict[str, set[str]] = {fid: set() for fid in facts}
    for eid, item in elements.items():
        if isinstance(item, dict):
            vals=item.get("fact_ids") if isinstance(item.get("fact_ids"),list) else []
            for fid in vals:
                if fid in expected_fact_elements: expected_fact_elements[fid].add(eid)
    for fid, item in facts.items():
        if not isinstance(item, dict): errors.append(f"SEMANTIC_FACT_RECORD_INVALID:{fid}"); continue
        if item.get("fact_kind") not in FACT_KINDS: errors.append(f"SEMANTIC_FACT_KIND_INVALID:{fid}")
        if item.get("status") not in FACT_STATUSES: errors.append(f"SEMANTIC_FACT_STATUS_INVALID:{fid}")
        if not nonempty(item.get("statement")): errors.append(f"SEMANTIC_FACT_STATEMENT_MISSING:{fid}")
        if not nonempty(item.get("analysis")): errors.append(f"SEMANTIC_FACT_ANALYSIS_MISSING:{fid}")
        eids=_safe_ids(item.get("element_ids"),errors,f"SEMANTIC_FACT_ELEMENT_IDS_INVALID:{fid}")
        if set(eids) != expected_fact_elements.get(fid, set()): errors.append(f"SEMANTIC_FACT_ELEMENT_BINDING_MISMATCH:{fid}")
        support=_safe_ids(item.get("supporting_evidence_ids"),errors,f"SEMANTIC_FACT_SUPPORT_IDS_INVALID:{fid}")
        contra=_safe_ids(item.get("contradicting_evidence_ids"),errors,f"SEMANTIC_FACT_CONTRA_IDS_INVALID:{fid}")
        item["element_ids"]=eids; item["supporting_evidence_ids"]=support; item["contradicting_evidence_ids"]=contra
        for evid in support + contra:
            if evid not in evidence: errors.append(f"SEMANTIC_FACT_UNKNOWN_EVIDENCE:{fid}:{evid}")
        status = item.get("status")
        if status == "ESTABLISHED" and not support: errors.append(f"SEMANTIC_FACT_ESTABLISHED_WITHOUT_SUPPORT:{fid}")
        if status == "DISPUTED" and (not support or not contra): errors.append(f"SEMANTIC_FACT_DISPUTED_WITHOUT_BOTH_SIDES:{fid}")
        if status == "CONTRADICTED" and not contra: errors.append(f"SEMANTIC_FACT_CONTRADICTED_WITHOUT_EVIDENCE:{fid}")
        if status == "UNSUPPORTED" and support: errors.append(f"SEMANTIC_FACT_UNSUPPORTED_WITH_SUPPORT:{fid}")
    expected_support: dict[str, set[str]] = {eid: set() for eid in evidence}
    expected_contra: dict[str, set[str]] = {eid: set() for eid in evidence}
    for fid, item in facts.items():
        if not isinstance(item, dict): continue
        support_vals=item.get("supporting_evidence_ids") if isinstance(item.get("supporting_evidence_ids"),list) else []
        contra_vals=item.get("contradicting_evidence_ids") if isinstance(item.get("contradicting_evidence_ids"),list) else []
        for evid in support_vals:
            if evid in expected_support: expected_support[evid].add(fid)
        for evid in contra_vals:
            if evid in expected_contra: expected_contra[evid].add(fid)
    for evid, item in evidence.items():
        if not isinstance(item, dict): errors.append(f"SEMANTIC_EVIDENCE_RECORD_INVALID:{evid}"); continue
        if item.get("evidence_type") not in EVIDENCE_TYPES: errors.append(f"SEMANTIC_EVIDENCE_TYPE_INVALID:{evid}")
        if item.get("reliability_status") not in EVIDENCE_RELIABILITY: errors.append(f"SEMANTIC_EVIDENCE_RELIABILITY_INVALID:{evid}")
        if not nonempty(item.get("description")): errors.append(f"SEMANTIC_EVIDENCE_DESCRIPTION_MISSING:{evid}")
        if not nonempty(item.get("provenance")): errors.append(f"SEMANTIC_EVIDENCE_PROVENANCE_MISSING:{evid}")
        if not nonempty(item.get("analysis")): errors.append(f"SEMANTIC_EVIDENCE_ANALYSIS_MISSING:{evid}")
        support_ids=_safe_ids(item.get("supports_fact_ids"),errors,f"SEMANTIC_EVIDENCE_SUPPORT_IDS_INVALID:{evid}")
        contra_ids=_safe_ids(item.get("contradicts_fact_ids"),errors,f"SEMANTIC_EVIDENCE_CONTRA_IDS_INVALID:{evid}")
        item["supports_fact_ids"]=support_ids; item["contradicts_fact_ids"]=contra_ids
        if set(support_ids) != expected_support.get(evid, set()): errors.append(f"SEMANTIC_EVIDENCE_SUPPORT_BINDING_MISMATCH:{evid}")
        if set(contra_ids) != expected_contra.get(evid, set()): errors.append(f"SEMANTIC_EVIDENCE_CONTRA_BINDING_MISMATCH:{evid}")
        if not expected_support.get(evid) and not expected_contra.get(evid): errors.append(f"SEMANTIC_EVIDENCE_ORPHAN:{evid}")
        et = item.get("evidence_type")
        if et == "CASE_TEXT": errors.extend(_case_text_anchor_errors(evid, item.get("anchor"), analysis, plan))
        elif et == "LOCAL_SNAPSHOT_UNIT": errors.extend(_local_unit_anchor_errors(evid, item.get("anchor"), analysis))
        elif et == "ARCHIVED_DOCUMENT": errors.extend(_archived_document_anchor_errors(evid, item.get("anchor"), plan, analysis))
        elif not isinstance(item.get("anchor"), dict) or not nonempty(item.get("anchor", {}).get("locator")): errors.append(f"EVIDENCE_ANCHOR_MISSING:{evid}")
        touched_claims: set[str] = set()
        for fid in expected_support.get(evid, set()) | expected_contra.get(evid, set()):
            fact = facts.get(fid, {})
            for element_id in fact.get("element_ids", []) if isinstance(fact, dict) else []:
                element = elements.get(element_id, {})
                if isinstance(element, dict) and element.get("claim_id"): touched_claims.add(element["claim_id"])
        if len(touched_claims) > 1:
            reuse = item.get("cross_claim_reuse")
            if not isinstance(reuse, dict): errors.append(f"SEMANTIC_EVIDENCE_CROSS_CLAIM_REUSE_MISSING:{evid}")
            else:
                for field in ("provenance", "scope_limitations", "analysis"):
                    if not nonempty(reuse.get(field)): errors.append(f"SEMANTIC_EVIDENCE_CROSS_CLAIM_REUSE_FIELD_MISSING:{evid}:{field}")

    anchor_groups: dict[str, list[str]] = {}
    evidence_claims: dict[str, set[str]] = {}
    for evid,item in evidence.items():
        if not isinstance(item,dict): continue
        claims_for_evidence=set()
        for fid in expected_support.get(evid,set()) | expected_contra.get(evid,set()):
            fact=facts.get(fid,{})
            element_ids=fact.get("element_ids",[]) if isinstance(fact,dict) and isinstance(fact.get("element_ids"),list) else []
            for element_id in element_ids:
                if not isinstance(element_id,str): continue
                element=elements.get(element_id,{})
                if isinstance(element,dict) and isinstance(element.get("claim_id"),str): claims_for_evidence.add(element["claim_id"])
        evidence_claims[evid]=claims_for_evidence
        fp=_anchor_fingerprint(item.get("evidence_type"),item.get("anchor"))
        if fp: anchor_groups.setdefault(fp,[]).append(evid)
    for fp,evid_ids in anchor_groups.items():
        union=set().union(*(evidence_claims.get(eid,set()) for eid in evid_ids))
        if len(union) <= 1: continue
        for evid in evid_ids:
            item=evidence.get(evid,{})
            reuse=item.get("cross_claim_reuse") if isinstance(item,dict) else None
            if not isinstance(reuse,dict): errors.append(f"SEMANTIC_EVIDENCE_ANCHOR_REUSE_MISSING:{evid}:{fp}"); continue
            claim_ids=_safe_ids(reuse.get("claim_ids"),errors,f"SEMANTIC_EVIDENCE_REUSE_CLAIM_IDS_INVALID:{evid}")
            if set(claim_ids)!=union: errors.append(f"SEMANTIC_EVIDENCE_REUSE_CLAIM_SET_MISMATCH:{evid}")
            for field in ("provenance","scope_limitations","analysis"):
                if not nonempty(reuse.get(field)): errors.append(f"SEMANTIC_EVIDENCE_CROSS_CLAIM_REUSE_FIELD_MISSING:{evid}:{field}")

    expected_authority_elements: dict[str, set[str]] = {aid: set() for aid in authorities}
    for eid, item in elements.items():
        if isinstance(item, dict):
            vals=item.get("authority_ids") if isinstance(item.get("authority_ids"),list) else []
            for aid in vals:
                if aid in expected_authority_elements: expected_authority_elements[aid].add(eid)
    source_usage = analysis.get("source_usage") if isinstance(analysis.get("source_usage"), dict) else {}
    for aid, item in authorities.items():
        if not isinstance(item, dict): errors.append(f"SEMANTIC_AUTHORITY_RECORD_INVALID:{aid}"); continue
        if item.get("authority_type") not in AUTHORITY_TYPES: errors.append(f"SEMANTIC_AUTHORITY_TYPE_INVALID:{aid}")
        if item.get("currentness_status") not in CURRENTNESS_STATES: errors.append(f"SEMANTIC_AUTHORITY_CURRENTNESS_INVALID:{aid}")
        for field in ("proposition", "analysis"):
            if not nonempty(item.get(field)): errors.append(f"SEMANTIC_AUTHORITY_FIELD_MISSING:{aid}:{field}")
        element_ids=_safe_ids(item.get("element_ids"),errors,f"SEMANTIC_AUTHORITY_ELEMENT_IDS_INVALID:{aid}")
        item["element_ids"]=element_ids
        if set(element_ids) != expected_authority_elements.get(aid, set()): errors.append(f"SEMANTIC_AUTHORITY_ELEMENT_BINDING_MISMATCH:{aid}")
        if not expected_authority_elements.get(aid): errors.append(f"SEMANTIC_AUTHORITY_ORPHAN:{aid}")
        mode = item.get("source_mode")
        if mode == "READ_SOURCE":
            ref=item.get("source_reference"); usage=source_usage.get(ref); trusted=trusted_source_records.get(ref)
            if not isinstance(trusted,dict): errors.append(f"SEMANTIC_AUTHORITY_SOURCE_NOT_IN_PACKET:{aid}:{ref}")
            if not isinstance(usage,dict) or usage.get("status")!="READ": errors.append(f"SEMANTIC_AUTHORITY_SOURCE_NOT_READ:{aid}:{ref}")
            else:
                if isinstance(trusted,dict) and usage.get("sha256")!=trusted.get("sha256"): errors.append(f"SEMANTIC_AUTHORITY_USAGE_HASH_UNTRUSTED:{aid}")
                if item.get("source_sha256")!=usage.get("sha256"): errors.append(f"SEMANTIC_AUTHORITY_SOURCE_HASH_MISMATCH:{aid}")
            if isinstance(trusted,dict) and item.get("authority_type")!="PROJECT_SOURCE": errors.append(f"SEMANTIC_AUTHORITY_TYPE_PROVENANCE_MISMATCH:{aid}")
            span=item.get("supporting_span")
            text=trusted.get("text") if isinstance(trusted,dict) else None
            if not isinstance(span,dict): errors.append(f"SEMANTIC_AUTHORITY_SPAN_MISSING:{aid}")
            elif not isinstance(text,str): errors.append(f"SEMANTIC_AUTHORITY_SOURCE_TEXT_UNAVAILABLE:{aid}")
            else:
                start,end=span.get("start"),span.get("end")
                if not isinstance(start,int) or not isinstance(end,int) or start<0 or end<=start or end>len(text): errors.append(f"SEMANTIC_AUTHORITY_SPAN_RANGE_INVALID:{aid}")
                elif span.get("sha256")!=_sha(text[start:end]): errors.append(f"SEMANTIC_AUTHORITY_SPAN_HASH_MISMATCH:{aid}")
            if item.get("currentness_status")=="VERIFIED_CURRENT" and (not isinstance(trusted,dict) or trusted.get("supports_verified_current") is not True): errors.append(f"SEMANTIC_AUTHORITY_CURRENTNESS_SOURCE_UNTRUSTED:{aid}")
        elif mode == "PENDING_OFFICIAL":
            if item.get("authority_type")!="PENDING_CURRENT": errors.append(f"SEMANTIC_AUTHORITY_PENDING_TYPE_MISMATCH:{aid}")
            if item.get("currentness_status") != "PENDING_CURRENT_VERIFICATION": errors.append(f"SEMANTIC_AUTHORITY_PENDING_STATE_MISMATCH:{aid}")
            if not nonempty(item.get("currentness_gap")): errors.append(f"SEMANTIC_AUTHORITY_CURRENTNESS_GAP_MISSING:{aid}")
        else:
            errors.append(f"SEMANTIC_AUTHORITY_SOURCE_MODE_INVALID:{aid}")
        if item.get("currentness_status") == "VERIFIED_CURRENT":
            for field in ("as_of", "official_identity_evidence"):
                if not nonempty(item.get(field)): errors.append(f"SEMANTIC_AUTHORITY_VERIFIED_FIELD_MISSING:{aid}:{field}")

    expected = _expected_edges(claim_map, elements, facts)
    actual = []
    for index, edge in enumerate(edges):
        if not isinstance(edge, dict): errors.append(f"SEMANTIC_EDGE_RECORD_INVALID:{index}"); continue
        parts=(edge.get("from_type"),edge.get("from_id"),edge.get("relation"),edge.get("to_type"),edge.get("to_id"))
        if not all(nonempty(x) for x in parts): errors.append(f"SEMANTIC_EDGE_FIELDS_INVALID:{index}"); continue
        tup=parts
        if edge.get("relation") not in EDGE_RELATIONS: errors.append(f"SEMANTIC_EDGE_RELATION_INVALID:{index}")
        actual.append(tup)
    if len(actual) != len(set(actual)): errors.append("SEMANTIC_EDGES_DUPLICATE")
    aset = set(actual)
    for edge in sorted(expected - aset): errors.append("SEMANTIC_EDGE_MISSING:" + ":".join(str(x) for x in edge))
    for edge in sorted(aset - expected): errors.append("SEMANTIC_EDGE_UNKNOWN:" + ":".join(str(x) for x in edge))
    return errors
