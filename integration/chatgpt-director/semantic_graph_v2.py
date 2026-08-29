from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any, Callable

PROTOCOL = "semantic-evidence-graph-v2/1"
ELEMENT_ASSESSMENTS = {"SATISFIED", "PARTIALLY_SUPPORTED", "CONTRADICTED", "UNSUPPORTED", "UNRESOLVED"}
FACT_STATUSES = {"ESTABLISHED", "PARTIALLY_SUPPORTED", "CONTRADICTED", "UNSUPPORTED", "UNRESOLVED"}
FACT_KINDS = {"FACT", "ALLEGATION", "INFERENCE", "NEGATIVE_FINDING", "PROCEDURAL_FACT"}
EVIDENCE_TYPES = {"CASE_TEXT", "LOCAL_SNAPSHOT_UNIT", "ARCHIVED_DOCUMENT"}
CURRENTNESS_STATES = {"PENDING_CURRENT_VERIFICATION"}
EDGE_RELATIONS = {
    "CLAIM_HAS_ELEMENT",
    "ELEMENT_HAS_FACT",
    "ELEMENT_GOVERNED_BY_AUTHORITY",
    "FACT_SUPPORTED_BY_EVIDENCE",
    "FACT_CONTRADICTED_BY_EVIDENCE",
}
SEMANTIC_ID_PATTERNS = {
    "ELEMENT": re.compile(r"S2-EL-[A-Z0-9]+(?:-[A-Z0-9]+)*\Z"),
    "FACT": re.compile(r"S2-FT-[A-Z0-9]+(?:-[A-Z0-9]+)*\Z"),
    "EVIDENCE": re.compile(r"S2-EV-[A-Z0-9]+(?:-[A-Z0-9]+)*\Z"),
    "AUTHORITY": re.compile(r"S2-AU-[A-Z0-9]+(?:-[A-Z0-9]+)*\Z"),
}
SEMANTIC_ID_MAX_LENGTH = 128
EDGE_ENDPOINTS = {
    "CLAIM_HAS_ELEMENT": ("CLAIM", "ELEMENT"),
    "ELEMENT_HAS_FACT": ("ELEMENT", "FACT"),
    "ELEMENT_GOVERNED_BY_AUTHORITY": ("ELEMENT", "AUTHORITY"),
    "FACT_SUPPORTED_BY_EVIDENCE": ("FACT", "EVIDENCE"),
    "FACT_CONTRADICTED_BY_EVIDENCE": ("FACT", "EVIDENCE"),
}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _canonical_semantic_id(value: Any, node_type: str) -> bool:
    if not isinstance(value, str) or not value or len(value) > SEMANTIC_ID_MAX_LENGTH:
        return False
    if value != value.strip() or unicodedata.normalize("NFKC", value) != value:
        return False
    if any(ord(ch) < 0x21 or ord(ch) > 0x7E for ch in value):
        return False
    pattern = SEMANTIC_ID_PATTERNS.get(node_type)
    return pattern is not None and pattern.fullmatch(value) is not None


def _safe_map(value: Any, errors: list[str], code: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        errors.append(code)
        return {}
    out: dict[str, Any] = {}
    for key, item in value.items():
        if not isinstance(key, str) or not key:
            errors.append(code)
            continue
        out[key] = item
    return out


def _safe_semantic_map(value: Any, errors: list[str], code: str, node_type: str) -> dict[str, Any]:
    raw = _safe_map(value, errors, code)
    out: dict[str, Any] = {}
    for key, item in raw.items():
        if not _canonical_semantic_id(key, node_type):
            errors.append(code + ":ID_INVALID")
            continue
        out[key] = item
    return out


def _safe_ids(value: Any, errors: list[str], code: str, require_nonempty: bool = False, expected_type: str | None = None) -> list[str]:
    if not isinstance(value, list):
        errors.append(code)
        return []
    out: list[str] = []
    raw_strings: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item:
            errors.append(code + ":TYPE_OR_EMPTY")
            continue
        raw_strings.append(item)
        if expected_type is not None and not _canonical_semantic_id(item, expected_type):
            errors.append(code + ":ID_INVALID")
            continue
        out.append(item)
    if len(raw_strings) != len(set(raw_strings)):
        errors.append(code + ":DUPLICATE")
    if require_nonempty and not out:
        errors.append(code + ":EMPTY")
    return out


def _semantic_identity_collision_errors(graph: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    exact_seen: dict[str, set[str]] = {}
    representation_seen: dict[str, set[str]] = {}
    for field in ("elements", "facts", "evidence", "authorities"):
        registry = graph.get(field)
        if not isinstance(registry, dict):
            continue
        for key in registry:
            if not isinstance(key, str):
                continue
            exact_seen.setdefault(key, set()).add(field)
            normalized = unicodedata.normalize("NFKC", key.strip()).casefold()
            representation_seen.setdefault(normalized, set()).add(key)
    if any(len(fields) > 1 for fields in exact_seen.values()):
        errors.append("SEM2_NODE_ID_COLLISION")
    if any(len(keys) > 1 for keys in representation_seen.values()):
        errors.append("SEM2_NODE_ID_REPRESENTATION_COLLISION")
    return errors


def _edge_endpoint_id_valid(node_type: Any, node_id: Any, claims: dict[str, Any]) -> bool:
    if node_type == "CLAIM":
        return isinstance(node_id, str) and node_id in claims
    if node_type in SEMANTIC_ID_PATTERNS:
        return _canonical_semantic_id(node_id, node_type)
    return False


def semantic_graph_v2_contract() -> dict[str, Any]:
    return {
        "protocol": PROTOCOL,
        "claim_inventory_exact": True,
        "claim_element_fact_evidence_authority_trace_required": True,
        "case_text_anchor_uses_utf8_byte_offsets": True,
        "local_unit_must_be_preflight_relevant": True,
        "archived_document_requires_exact_case_read": True,
        "local_authority_requires_verified_source_handle_span": True,
        "local_authority_cannot_prove_current_law": True,
        "cross_claim_anchor_reuse_requires_declaration": True,
        "exact_edge_set_required": True,
        "canonical_semantic_node_ids_required": True,
        "semantic_node_id_namespaces": {"ELEMENT":"S2-EL-*","FACT":"S2-FT-*","EVIDENCE":"S2-EV-*","AUTHORITY":"S2-AU-*"},
    }


def _case_text_anchor_errors(evidence_id: str, anchor: Any, analysis: dict[str, Any], plan: dict[str, Any]) -> list[str]:
    if not isinstance(anchor, dict):
        return [f"SEM2_EVIDENCE_ANCHOR_MISSING:{evidence_id}"]
    data = analysis.get("case_text", "").encode("utf-8") if isinstance(analysis.get("case_text"), str) else b""
    errors: list[str] = []
    if anchor.get("case_sha256") != plan.get("case_sha256") or anchor.get("case_sha256") != _sha(data):
        errors.append(f"SEM2_CASE_TEXT_CASE_HASH_MISMATCH:{evidence_id}")
    start, end = anchor.get("byte_start"), anchor.get("byte_end")
    if not isinstance(start, int) or isinstance(start, bool) or not isinstance(end, int) or isinstance(end, bool):
        errors.append(f"SEM2_CASE_TEXT_RANGE_TYPE_INVALID:{evidence_id}")
        return errors
    if start < 0 or end <= start or end > len(data):
        errors.append(f"SEM2_CASE_TEXT_RANGE_INVALID:{evidence_id}")
        return errors
    raw = data[start:end]
    if anchor.get("span_sha256") != _sha(raw):
        errors.append(f"SEM2_CASE_TEXT_SPAN_HASH_MISMATCH:{evidence_id}")
    try:
        raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        errors.append(f"SEM2_CASE_TEXT_SPAN_NOT_UTF8_BOUNDARY:{evidence_id}")
    return errors


def _local_unit_anchor_errors(evidence_id: str, anchor: Any, analysis: dict[str, Any]) -> list[str]:
    if not isinstance(anchor, dict):
        return [f"SEM2_EVIDENCE_ANCHOR_MISSING:{evidence_id}"]
    pre = analysis.get("local_case_preflight") if isinstance(analysis.get("local_case_preflight"), dict) else {}
    screens = pre.get("inbox_screen") if isinstance(pre.get("inbox_screen"), dict) else {}
    relative_path = anchor.get("relative_path")
    screen = screens.get(relative_path)
    if not isinstance(screen, dict) or screen.get("disposition") != "RELEVANT":
        return [f"SEM2_LOCAL_UNIT_NOT_RELEVANT:{evidence_id}:{relative_path}"]
    assessments = screen.get("unit_assessments") if isinstance(screen.get("unit_assessments"), dict) else {}
    key = anchor.get("assessment_key")
    assessment = assessments.get(key)
    if not isinstance(assessment, dict) or assessment.get("disposition") != "RELEVANT":
        return [f"SEM2_LOCAL_UNIT_ASSESSMENT_NOT_RELEVANT:{evidence_id}:{key}"]
    required = {
        "snapshot_id": screen.get("snapshot_id"),
        "retrieval_id": screen.get("retrieval_id"),
        "assessment_key": key,
        "unit_sha256": assessment.get("unit_sha256"),
        "start": assessment.get("start"),
        "end": assessment.get("end"),
    }
    errors: list[str] = []
    for field, expected in required.items():
        if anchor.get(field) != expected:
            errors.append(f"SEM2_LOCAL_UNIT_BINDING_MISMATCH:{evidence_id}:{field}")
    return errors


def _archive_anchor_errors(evidence_id: str, anchor: Any, analysis: dict[str, Any], plan: dict[str, Any]) -> list[str]:
    if not isinstance(anchor, dict):
        return [f"SEM2_EVIDENCE_ANCHOR_MISSING:{evidence_id}"]
    case_id, digest = anchor.get("case_id"), anchor.get("document_sha256")
    cases = {x.get("case_id"): x for x in plan.get("local_case_inventory", {}).get("case_archives", []) if isinstance(x, dict)}
    case = cases.get(case_id)
    if not isinstance(case, dict):
        return [f"SEM2_ARCHIVE_CASE_UNKNOWN:{evidence_id}:{case_id}"]
    errors: list[str] = []
    documents = {x.get("sha256") for x in case.get("documents", []) if isinstance(x, dict)}
    if digest not in documents:
        errors.append(f"SEM2_ARCHIVE_DOCUMENT_HASH_UNKNOWN:{evidence_id}")
    if not _nonempty(anchor.get("locator")):
        errors.append(f"SEM2_ARCHIVE_LOCATOR_MISSING:{evidence_id}")
    pre = analysis.get("local_case_preflight") if isinstance(analysis.get("local_case_preflight"), dict) else {}
    relevant = pre.get("relevant_case_ids") if isinstance(pre.get("relevant_case_ids"), list) else []
    reads = pre.get("archive_case_reads") if isinstance(pre.get("archive_case_reads"), dict) else {}
    read = reads.get(case_id)
    if case_id not in relevant or not isinstance(read, dict):
        errors.append(f"SEM2_ARCHIVE_CASE_NOT_READ:{evidence_id}:{case_id}")
        return errors
    if read.get("case_json_sha256") != case.get("case_json", {}).get("sha256"):
        errors.append(f"SEM2_ARCHIVE_CASE_JSON_HASH_MISMATCH:{evidence_id}:{case_id}")
    if read.get("case_md_sha256") != case.get("case_md", {}).get("sha256"):
        errors.append(f"SEM2_ARCHIVE_CASE_MD_HASH_MISMATCH:{evidence_id}:{case_id}")
    return errors


def _anchor_fingerprint(evidence_type: str, anchor: Any) -> str | None:
    if not isinstance(anchor, dict):
        return None
    fields = {
        "CASE_TEXT": ("case_sha256", "byte_start", "byte_end", "span_sha256"),
        "LOCAL_SNAPSHOT_UNIT": ("relative_path", "snapshot_id", "retrieval_id", "assessment_key", "unit_sha256", "start", "end"),
        "ARCHIVED_DOCUMENT": ("case_id", "document_sha256", "locator"),
    }.get(evidence_type)
    if fields is None:
        return None
    payload = [evidence_type] + [[field, anchor.get(field)] for field in fields]
    return _sha(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def _expected_edges(claim_map: dict[str, list[str]], elements: dict[str, Any], facts: dict[str, Any]) -> set[tuple[str, str, str, str, str]]:
    expected: set[tuple[str, str, str, str, str]] = set()
    for claim_id, element_ids in claim_map.items():
        for element_id in element_ids:
            expected.add(("CLAIM", claim_id, "CLAIM_HAS_ELEMENT", "ELEMENT", element_id))
    for element_id, item in elements.items():
        if not isinstance(item, dict):
            continue
        for fact_id in item.get("fact_ids", []) if isinstance(item.get("fact_ids"), list) else []:
            if isinstance(fact_id, str):
                expected.add(("ELEMENT", element_id, "ELEMENT_HAS_FACT", "FACT", fact_id))
        for authority_id in item.get("authority_ids", []) if isinstance(item.get("authority_ids"), list) else []:
            if isinstance(authority_id, str):
                expected.add(("ELEMENT", element_id, "ELEMENT_GOVERNED_BY_AUTHORITY", "AUTHORITY", authority_id))
    for fact_id, item in facts.items():
        if not isinstance(item, dict):
            continue
        for evidence_id in item.get("supporting_evidence_ids", []) if isinstance(item.get("supporting_evidence_ids"), list) else []:
            if isinstance(evidence_id, str):
                expected.add(("FACT", fact_id, "FACT_SUPPORTED_BY_EVIDENCE", "EVIDENCE", evidence_id))
        for evidence_id in item.get("contradicting_evidence_ids", []) if isinstance(item.get("contradicting_evidence_ids"), list) else []:
            if isinstance(evidence_id, str):
                expected.add(("FACT", fact_id, "FACT_CONTRADICTED_BY_EVIDENCE", "EVIDENCE", evidence_id))
    return expected


def validate_semantic_graph_v2(
    analysis: dict[str, Any],
    plan: dict[str, Any],
    verify_source_span: Callable[[dict[str, Any]], dict[str, Any]],
) -> list[str]:
    errors: list[str] = []
    graph = analysis.get("semantic_graph_v2")
    if not isinstance(graph, dict):
        return ["SEM2_GRAPH_MISSING"]
    if graph.get("protocol") != PROTOCOL:
        errors.append("SEM2_PROTOCOL_MISMATCH")
    if graph.get("plan_hash") != plan.get("plan_hash"):
        errors.append("SEM2_PLAN_HASH_MISMATCH")

    claims = _safe_map(analysis.get("claim_registry"), errors, "SEM2_CLAIM_REGISTRY_INVALID")
    claim_map = _safe_map(graph.get("claim_elements"), errors, "SEM2_CLAIM_ELEMENT_MAP_INVALID")
    errors.extend(_semantic_identity_collision_errors(graph))
    elements = _safe_semantic_map(graph.get("elements"), errors, "SEM2_ELEMENT_REGISTRY_INVALID", "ELEMENT")
    facts = _safe_semantic_map(graph.get("facts"), errors, "SEM2_FACT_REGISTRY_INVALID", "FACT")
    evidence = _safe_semantic_map(graph.get("evidence"), errors, "SEM2_EVIDENCE_REGISTRY_INVALID", "EVIDENCE")
    authorities = _safe_semantic_map(graph.get("authorities"), errors, "SEM2_AUTHORITY_REGISTRY_INVALID", "AUTHORITY")
    edges = graph.get("edges")
    if not isinstance(edges, list):
        errors.append("SEM2_EDGE_LIST_INVALID")
        edges = []

    if set(claim_map) != set(claims):
        for claim_id in sorted(set(claims) - set(claim_map)):
            errors.append(f"SEM2_CLAIM_UNTRACED:{claim_id}")
        for claim_id in sorted(set(claim_map) - set(claims)):
            errors.append(f"SEM2_UNKNOWN_CLAIM:{claim_id}")

    clean_claim_map: dict[str, list[str]] = {}
    for claim_id, raw_element_ids in claim_map.items():
        element_ids = _safe_ids(raw_element_ids, errors, f"SEM2_CLAIM_ELEMENT_IDS_INVALID:{claim_id}", True, "ELEMENT")
        clean_claim_map[claim_id] = element_ids
        for element_id in element_ids:
            if element_id not in elements:
                errors.append(f"SEM2_CLAIM_UNKNOWN_ELEMENT:{claim_id}:{element_id}")

    expected_fact_elements: dict[str, set[str]] = {fact_id: set() for fact_id in facts}
    expected_authority_elements: dict[str, set[str]] = {authority_id: set() for authority_id in authorities}
    clean_element_facts: dict[str, list[str]] = {}
    clean_element_authorities: dict[str, list[str]] = {}
    for element_id, item in elements.items():
        if not isinstance(item, dict):
            errors.append(f"SEM2_ELEMENT_RECORD_INVALID:{element_id}")
            continue
        claim_id = item.get("claim_id")
        if not isinstance(claim_id, str) or claim_id not in claims:
            errors.append(f"SEM2_ELEMENT_CLAIM_INVALID:{element_id}:{claim_id}")
        elif element_id not in clean_claim_map.get(claim_id, []):
            errors.append(f"SEM2_ELEMENT_CLAIM_BINDING_MISMATCH:{element_id}:{claim_id}")
        if not _nonempty(item.get("label")):
            errors.append(f"SEM2_ELEMENT_LABEL_MISSING:{element_id}")
        if not _nonempty(item.get("analysis")):
            errors.append(f"SEM2_ELEMENT_ANALYSIS_MISSING:{element_id}")
        if item.get("assessment") not in ELEMENT_ASSESSMENTS:
            errors.append(f"SEM2_ELEMENT_ASSESSMENT_INVALID:{element_id}")
        fact_ids = _safe_ids(item.get("fact_ids"), errors, f"SEM2_ELEMENT_FACT_IDS_INVALID:{element_id}", True, "FACT")
        authority_ids = _safe_ids(item.get("authority_ids"), errors, f"SEM2_ELEMENT_AUTHORITY_IDS_INVALID:{element_id}", True, "AUTHORITY")
        clean_element_facts[element_id] = fact_ids
        clean_element_authorities[element_id] = authority_ids
        for fact_id in fact_ids:
            if fact_id not in facts:
                errors.append(f"SEM2_ELEMENT_UNKNOWN_FACT:{element_id}:{fact_id}")
            else:
                expected_fact_elements.setdefault(fact_id, set()).add(element_id)
        for authority_id in authority_ids:
            if authority_id not in authorities:
                errors.append(f"SEM2_ELEMENT_UNKNOWN_AUTHORITY:{element_id}:{authority_id}")
            else:
                expected_authority_elements.setdefault(authority_id, set()).add(element_id)

    expected_support: dict[str, set[str]] = {evidence_id: set() for evidence_id in evidence}
    expected_contra: dict[str, set[str]] = {evidence_id: set() for evidence_id in evidence}
    clean_fact_elements: dict[str, list[str]] = {}
    clean_fact_support: dict[str, list[str]] = {}
    clean_fact_contra: dict[str, list[str]] = {}

    for fact_id, item in facts.items():
        if not isinstance(item, dict):
            errors.append(f"SEM2_FACT_RECORD_INVALID:{fact_id}")
            continue
        element_ids = _safe_ids(item.get("element_ids"), errors, f"SEM2_FACT_ELEMENT_IDS_INVALID:{fact_id}", True, "ELEMENT")
        clean_fact_elements[fact_id] = element_ids
        if set(element_ids) != expected_fact_elements.get(fact_id, set()):
            errors.append(f"SEM2_FACT_ELEMENT_BINDING_MISMATCH:{fact_id}")
        if not expected_fact_elements.get(fact_id):
            errors.append(f"SEM2_FACT_ORPHAN:{fact_id}")
        if item.get("fact_kind") not in FACT_KINDS:
            errors.append(f"SEM2_FACT_KIND_INVALID:{fact_id}")
        status = item.get("status")
        if status not in FACT_STATUSES:
            errors.append(f"SEM2_FACT_STATUS_INVALID:{fact_id}")
        if not _nonempty(item.get("statement")):
            errors.append(f"SEM2_FACT_STATEMENT_MISSING:{fact_id}")
        if not _nonempty(item.get("analysis")):
            errors.append(f"SEM2_FACT_ANALYSIS_MISSING:{fact_id}")
        support = _safe_ids(item.get("supporting_evidence_ids"), errors, f"SEM2_FACT_SUPPORT_IDS_INVALID:{fact_id}", expected_type="EVIDENCE")
        contra = _safe_ids(item.get("contradicting_evidence_ids"), errors, f"SEM2_FACT_CONTRA_IDS_INVALID:{fact_id}", expected_type="EVIDENCE")
        clean_fact_support[fact_id] = support
        clean_fact_contra[fact_id] = contra
        if status in {"ESTABLISHED", "PARTIALLY_SUPPORTED"} and not support:
            errors.append(f"SEM2_FACT_SUPPORT_REQUIRED:{fact_id}:{status}")
        if status == "CONTRADICTED" and not contra:
            errors.append(f"SEM2_FACT_CONTRADICTION_REQUIRED:{fact_id}")
        for evidence_id in support:
            if evidence_id not in evidence:
                errors.append(f"SEM2_FACT_UNKNOWN_EVIDENCE:{fact_id}:{evidence_id}")
            else:
                expected_support.setdefault(evidence_id, set()).add(fact_id)
        for evidence_id in contra:
            if evidence_id not in evidence:
                errors.append(f"SEM2_FACT_UNKNOWN_EVIDENCE:{fact_id}:{evidence_id}")
            else:
                expected_contra.setdefault(evidence_id, set()).add(fact_id)
    evidence_claims: dict[str, set[str]] = {evidence_id: set() for evidence_id in evidence}
    anchor_groups: dict[str, list[str]] = {}
    for evidence_id, item in evidence.items():
        if not isinstance(item, dict):
            errors.append(f"SEM2_EVIDENCE_RECORD_INVALID:{evidence_id}")
            continue
        evidence_type = item.get("evidence_type")
        if evidence_type not in EVIDENCE_TYPES:
            errors.append(f"SEM2_EVIDENCE_TYPE_INVALID:{evidence_id}")
        if not _nonempty(item.get("description")):
            errors.append(f"SEM2_EVIDENCE_DESCRIPTION_MISSING:{evidence_id}")
        if not _nonempty(item.get("provenance")):
            errors.append(f"SEM2_EVIDENCE_PROVENANCE_MISSING:{evidence_id}")
        if not _nonempty(item.get("analysis")):
            errors.append(f"SEM2_EVIDENCE_ANALYSIS_MISSING:{evidence_id}")
        support_ids = _safe_ids(item.get("supports_fact_ids"), errors, f"SEM2_EVIDENCE_SUPPORT_IDS_INVALID:{evidence_id}", expected_type="FACT")
        contra_ids = _safe_ids(item.get("contradicts_fact_ids"), errors, f"SEM2_EVIDENCE_CONTRA_IDS_INVALID:{evidence_id}", expected_type="FACT")
        if set(support_ids) != expected_support.get(evidence_id, set()):
            errors.append(f"SEM2_EVIDENCE_SUPPORT_BINDING_MISMATCH:{evidence_id}")
        if set(contra_ids) != expected_contra.get(evidence_id, set()):
            errors.append(f"SEM2_EVIDENCE_CONTRA_BINDING_MISMATCH:{evidence_id}")
        if not expected_support.get(evidence_id) and not expected_contra.get(evidence_id):
            errors.append(f"SEM2_EVIDENCE_ORPHAN:{evidence_id}")
        anchor = item.get("anchor")
        if evidence_type == "CASE_TEXT":
            errors.extend(_case_text_anchor_errors(evidence_id, anchor, analysis, plan))
        elif evidence_type == "LOCAL_SNAPSHOT_UNIT":
            errors.extend(_local_unit_anchor_errors(evidence_id, anchor, analysis))
        elif evidence_type == "ARCHIVED_DOCUMENT":
            errors.extend(_archive_anchor_errors(evidence_id, anchor, analysis, plan))

        for fact_id in expected_support.get(evidence_id, set()) | expected_contra.get(evidence_id, set()):
            for element_id in clean_fact_elements.get(fact_id, []):
                element = elements.get(element_id)
                if isinstance(element, dict) and isinstance(element.get("claim_id"), str):
                    evidence_claims[evidence_id].add(element["claim_id"])
        fingerprint = _anchor_fingerprint(evidence_type, anchor)
        if fingerprint:
            anchor_groups.setdefault(fingerprint, []).append(evidence_id)

    for fingerprint, evidence_ids in anchor_groups.items():
        union: set[str] = set()
        for evidence_id in evidence_ids:
            union.update(evidence_claims.get(evidence_id, set()))
        for evidence_id in evidence_ids:
            item = evidence.get(evidence_id)
            reuse = item.get("cross_claim_reuse") if isinstance(item, dict) else None
            if len(union) > 1 and not isinstance(reuse, dict):
                errors.append(f"SEM2_CROSS_CLAIM_REUSE_MISSING:{evidence_id}:{fingerprint}")
                continue
            if not isinstance(reuse, dict):
                continue
            claim_ids = _safe_ids(reuse.get("claim_ids"), errors, f"SEM2_REUSE_CLAIM_IDS_INVALID:{evidence_id}")
            if set(claim_ids) != union:
                errors.append(f"SEM2_REUSE_CLAIM_SET_MISMATCH:{evidence_id}")
            for field in ("provenance", "scope_limitations", "analysis"):
                if not _nonempty(reuse.get(field)):
                    errors.append(f"SEM2_REUSE_FIELD_MISSING:{evidence_id}:{field}")

    for authority_id, item in authorities.items():
        if not isinstance(item, dict):
            errors.append(f"SEM2_AUTHORITY_RECORD_INVALID:{authority_id}")
            continue
        element_ids = _safe_ids(item.get("element_ids"), errors, f"SEM2_AUTHORITY_ELEMENT_IDS_INVALID:{authority_id}", True, "ELEMENT")
        if set(element_ids) != expected_authority_elements.get(authority_id, set()):
            errors.append(f"SEM2_AUTHORITY_ELEMENT_BINDING_MISMATCH:{authority_id}")
        if not expected_authority_elements.get(authority_id):
            errors.append(f"SEM2_AUTHORITY_ORPHAN:{authority_id}")
        if not _nonempty(item.get("proposition")):
            errors.append(f"SEM2_AUTHORITY_PROPOSITION_MISSING:{authority_id}")
        if not _nonempty(item.get("analysis")):
            errors.append(f"SEM2_AUTHORITY_ANALYSIS_MISSING:{authority_id}")
        if item.get("currentness_status") not in CURRENTNESS_STATES:
            errors.append(f"SEM2_AUTHORITY_CURRENTNESS_INVALID:{authority_id}")
        mode = item.get("authority_mode")
        forbidden = {"reference", "path", "source_reference", "canonical_source_path", "supporting_span"}
        if any(field in item for field in forbidden):
            errors.append(f"SEM2_AUTHORITY_RAW_SOURCE_IDENTITY_FORBIDDEN:{authority_id}")
        if mode == "LOCAL_SOURCE_HANDLE_SPAN":
            if item.get("authority_type") != "LOCAL_ROUTING_REFERENCE":
                errors.append(f"SEM2_AUTHORITY_LOCAL_TYPE_INVALID:{authority_id}")
            if item.get("currentness_status") != "PENDING_CURRENT_VERIFICATION":
                errors.append(f"SEM2_AUTHORITY_LOCAL_CURRENTNESS_FORBIDDEN:{authority_id}")
            if not _nonempty(item.get("currentness_gap")):
                errors.append(f"SEM2_AUTHORITY_CURRENTNESS_GAP_MISSING:{authority_id}")
            token = item.get("source_span_token")
            if not isinstance(token, dict):
                errors.append(f"SEM2_AUTHORITY_SOURCE_SPAN_TOKEN_MISSING:{authority_id}")
            else:
                try:
                    verified = verify_source_span(token)
                    if not isinstance(verified, dict) or verified.get("valid") is not True:
                        errors.append(f"SEM2_AUTHORITY_SOURCE_SPAN_VERIFY_FAILED:{authority_id}")
                except Exception:
                    errors.append(f"SEM2_AUTHORITY_SOURCE_SPAN_VERIFY_FAILED:{authority_id}")
        elif mode == "PENDING_OFFICIAL":
            if item.get("authority_type") != "PENDING_CURRENT":
                errors.append(f"SEM2_AUTHORITY_PENDING_TYPE_INVALID:{authority_id}")
            if item.get("currentness_status") != "PENDING_CURRENT_VERIFICATION":
                errors.append(f"SEM2_AUTHORITY_PENDING_CURRENTNESS_INVALID:{authority_id}")
            if not _nonempty(item.get("currentness_gap")):
                errors.append(f"SEM2_AUTHORITY_CURRENTNESS_GAP_MISSING:{authority_id}")
            if "source_span_token" in item:
                errors.append(f"SEM2_AUTHORITY_PENDING_TOKEN_FORBIDDEN:{authority_id}")
        else:
            errors.append(f"SEM2_AUTHORITY_MODE_INVALID:{authority_id}")

    for element_id, item in elements.items():
        if not isinstance(item, dict):
            continue
        status = item.get("assessment")
        fact_statuses = {
            facts[fact_id].get("status")
            for fact_id in clean_element_facts.get(element_id, [])
            if isinstance(facts.get(fact_id), dict)
        }
        if status == "PARTIALLY_SUPPORTED" and not fact_statuses.intersection({"ESTABLISHED", "PARTIALLY_SUPPORTED"}):
            errors.append(f"SEM2_ELEMENT_PARTIAL_WITHOUT_SUPPORT:{element_id}")
        if status == "CONTRADICTED" and "CONTRADICTED" not in fact_statuses:
            errors.append(f"SEM2_ELEMENT_CONTRADICTED_WITHOUT_FACT:{element_id}")
        if status == "SATISFIED":
            errors.append(f"SEM2_ELEMENT_SATISFIED_WITHOUT_CURRENT_OFFICIAL_AUTHORITY:{element_id}")
    expected_edges = _expected_edges(clean_claim_map, elements, facts)
    actual_edges: list[tuple[str, str, str, str, str]] = []
    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            errors.append(f"SEM2_EDGE_RECORD_INVALID:{index}")
            continue
        relation = edge.get("relation")
        if relation not in EDGE_RELATIONS:
            errors.append(f"SEM2_EDGE_RELATION_INVALID:{index}")
            continue
        from_type, from_id = edge.get("from_type"), edge.get("from_id")
        to_type, to_id = edge.get("to_type"), edge.get("to_id")
        if (from_type, to_type) != EDGE_ENDPOINTS[relation]:
            errors.append(f"SEM2_EDGE_ENDPOINT_TYPES_INVALID:{index}")
            continue
        if not _edge_endpoint_id_valid(from_type, from_id, claims) or not _edge_endpoint_id_valid(to_type, to_id, claims):
            errors.append(f"SEM2_EDGE_ENDPOINT_ID_INVALID:{index}")
            continue
        actual_edges.append((from_type, from_id, relation, to_type, to_id))
    if len(actual_edges) != len(set(actual_edges)):
        errors.append("SEM2_EDGES_DUPLICATE")
    actual_set = set(actual_edges)
    for edge in sorted(expected_edges - actual_set):
        errors.append("SEM2_EDGE_MISSING:" + ":".join(edge))
    for edge in sorted(actual_set - expected_edges):
        errors.append("SEM2_EDGE_EXTRA:" + ":".join(edge))
    return errors
