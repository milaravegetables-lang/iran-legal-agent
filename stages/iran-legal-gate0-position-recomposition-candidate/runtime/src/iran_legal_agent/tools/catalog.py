"""Frozen catalog for all 58 executable tools."""
from __future__ import annotations

from typing import Any

from ..models import AuthorizationClass
from ..schema_validation import strict_object
from ..version import RUNTIME_VERSION, TOOL_CONTRACT_BASELINE_VERSION
from .contracts import ToolSpec


S = {"type": "string", "minLength": 1, "maxLength": 4000}
SHORT = {"type": "string", "minLength": 1, "maxLength": 256}
N_SHORT = {"type": ["string", "null"], "minLength": 1, "maxLength": 256}
N_STR = {"type": ["string", "null"], "minLength": 1, "maxLength": 20000}
BOOL = {"type": "boolean"}
INT = {"type": "integer", "minimum": 0, "maximum": 100000}
N_INT = {"type": ["integer", "null"], "minimum": 0, "maximum": 100000}
NUMBER = {"type": "number"}
DATE = {"type": "string", "format": "date"}
URI = {"type": "string", "format": "uri", "maxLength": 2048}
OBJ = {"type": "object"}
ARR_STR = {"type": "array", "items": SHORT, "maxItems": 64, "uniqueItems": True}
ARR_OBJ = {"type": "array", "items": {"type": "object"}, "maxItems": 64}
BASE64 = {"type": "string", "minLength": 1, "maxLength": 16000000}

OUTPUT = strict_object(
    {
        "ok": BOOL,
        "tool_id": SHORT,
        "case_id": SHORT,
        "result": OBJ,
        "warnings": {"type": "array", "items": S, "maxItems": 64},
        "error": {"type": ["object", "null"]},
        "audit_event_id": N_SHORT,
    }
)


def _spec(
    tool_id: str,
    family: str,
    description: str,
    properties: dict[str, dict[str, Any]],
    reads: tuple[str, ...],
    writes: tuple[str, ...],
    authorization: AuthorizationClass,
    *,
    required: list[str] | None = None,
    case_scope: str = "CASE_REQUIRED",
    timeout: int = 20,
    retry: int = 0,
    guards: tuple[str, ...] = ("STRICT_SCHEMA", "CASE_ISOLATION", "NO_EXTERNAL_ACTION"),
) -> ToolSpec:
    return ToolSpec(
        tool_id=tool_id,
        family=family,
        description=description,
        input_schema=strict_object(properties, required),
        output_schema=OUTPUT,
        reads=reads,
        writes=writes,
        case_scope=case_scope,
        authorization_class=authorization,
        preconditions=("CORE_VERIFIED",) + (() if case_scope == "GLOBAL_CREATE" else ("CASE_EXISTS",)),
        guardrails=guards,
        error_codes=("TOOL_SCHEMA_INVALID", "TOOL_UNAUTHORIZED", "SCOPE_DENIED_OR_NOT_FOUND", "TOOL_FAILED_CLOSED"),
        timeout_seconds=timeout,
        retry_limit=retry,
        idempotency="REQUEST_ID_REQUIRED" if writes else "READ_ONLY",
        audit_event=f"TOOL.{tool_id}",
        fail_closed_rule="No undeclared read/write or external effect; return a safe typed error on any uncertainty.",
    )


def build_tool_catalog() -> dict[str, ToolSpec]:
    E = AuthorizationClass.CASE_EDITOR
    R = AuthorizationClass.CASE_READER
    L = AuthorizationClass.LEGAL_OPERATOR
    H = AuthorizationClass.HUMAN_REVIEWER
    specs = [
        _spec("create_case", "case", "Create a new isolated advisory case.", {"title": N_SHORT, "metadata": OBJ, "provenance": OBJ, "idempotency_key": N_SHORT}, (), ("CASE",), E, case_scope="GLOBAL_CREATE"),
        _spec("get_case", "case", "Read one case summary.", {}, ("CASE",), (), R),
        _spec("update_case_metadata", "case", "Version case metadata without changing protected core data.", {"metadata_patch": OBJ, "provenance": OBJ, "expected_version": N_INT}, ("CASE",), ("CASE",), E),
        _spec("list_case_items", "case", "List current or historical case-scoped records.", {"record_type": N_SHORT, "include_stale": BOOL, "current_only": BOOL, "limit": INT}, ("CASE_RECORDS",), (), R),
        _spec("create_matter", "case", "Create a matter under the current case.", {"title": SHORT, "description": N_STR, "provenance": OBJ}, ("CASE",), ("MATTER",), E),
        _spec("link_entity", "case", "Create an explicit entity and role record; names never auto-merge.", {"display_name": SHORT, "attributes": OBJ, "role": SHORT, "event_id": N_SHORT, "provenance": OBJ}, ("CASE",), ("ENTITY", "ROLE_AT_EVENT"), E),
        _spec("get_case_state", "case", "Return counts, states, and blockers for a case.", {}, ("CASE_RECORDS",), (), R),

        _spec("register_document", "document", "Ingest immutable caller-supplied bytes as an untrusted document.", {"filename": SHORT, "content_base64": BASE64, "provenance": OBJ, "idempotency_key": N_SHORT}, ("CASE",), ("DOCUMENT", "DOCUMENT_VERSION", "BLOB"), E, timeout=30),
        _spec("register_document_version", "document", "Register a new immutable version of an existing document.", {"document_id": SHORT, "filename": SHORT, "content_base64": BASE64, "provenance": OBJ}, ("DOCUMENT", "DOCUMENT_VERSION"), ("DOCUMENT_VERSION", "BLOB", "DEPENDENCY_STATE"), E, timeout=30),
        _spec("get_document", "document", "Read a case-scoped document or document version.", {"record_id": SHORT, "version": N_INT}, ("DOCUMENT", "DOCUMENT_VERSION"), (), R),
        _spec("extract_document_metadata", "document", "Return bounded extraction and rendition metadata, not instructions.", {"record_id": SHORT}, ("DOCUMENT", "DOCUMENT_VERSION"), (), R),
        _spec("compare_document_versions", "document", "Compare two versions of the same document by hash and bounded text diff.", {"left_version_id": SHORT, "right_version_id": SHORT}, ("DOCUMENT_VERSION",), (), R),
        _spec("build_rendition_manifest", "document", "Version a document-version record with explicit rendition completeness.", {"document_version_id": SHORT, "page_or_sheet_count": N_INT, "rendered_units": INT, "missing_units": ARR_STR, "notes": N_STR}, ("DOCUMENT_VERSION",), ("DOCUMENT_VERSION", "DEPENDENCY_STATE"), E),
        _spec("mark_incomplete_rendering", "document", "Mark a rendition incomplete and invalidate dependent claims/drafts.", {"document_version_id": SHORT, "reason": S}, ("DOCUMENT_VERSION",), ("DOCUMENT_VERSION", "DEPENDENCY_STATE"), E),

        _spec("add_event", "timeline", "Add a sourced event to the case timeline.", {"event_date": DATE, "event_type": SHORT, "description": S, "source_record_ids": ARR_STR, "provenance": OBJ}, ("CASE_RECORDS",), ("EVENT",), E),
        _spec("build_timeline", "timeline", "Build and store a chronological timeline from current events.", {}, ("EVENT",), ("TIMELINE",), E),
        _spec("detect_timeline_conflicts", "timeline", "Detect same-key event inconsistencies without inventing resolution.", {}, ("EVENT",), (), R),

        _spec("compile_legal_questions", "legal_question", "Create bounded legal questions from explicit candidates.", {"questions": ARR_OBJ, "origin": SHORT}, ("CASE_RECORDS",), ("LEGAL_QUESTION",), E),
        _spec("get_question", "legal_question", "Read one case-scoped legal question.", {"question_id": SHORT}, ("LEGAL_QUESTION",), (), R),
        _spec("update_question_status", "legal_question", "Version a question's status and invalidate dependents.", {"question_id": SHORT, "status": SHORT, "reason": N_STR}, ("LEGAL_QUESTION",), ("LEGAL_QUESTION", "DEPENDENCY_STATE"), E),

        _spec("select_workflows", "workflow", "Select protected-core workflows deterministically or validate explicit IDs.", {"intent": S, "requested_workflow_ids": ARR_STR}, ("CORE_WORKFLOW_REGISTRY",), (), L),
        _spec("get_workflow_contract", "workflow", "Read an exact protected-core workflow contract.", {"workflow_id": SHORT}, ("CORE_WORKFLOW_REGISTRY",), (), R),
        _spec("validate_required_gates", "workflow", "Compare completed gates with the protected-core required set.", {"workflow_ids": ARR_STR, "completed_gates": ARR_STR}, ("CORE_WORKFLOW_REGISTRY",), (), L),
        _spec("validate_required_edges", "workflow", "Compare completed edges with the protected-core required set.", {"workflow_ids": ARR_STR, "completed_edges": ARR_STR}, ("CORE_WORKFLOW_REGISTRY",), (), L),

        _spec("register_evidence", "evidence", "Register sourced evidence and its dependencies.", {"evidence_type": SHORT, "description": S, "source_record_ids": ARR_STR, "provenance": OBJ}, ("DOCUMENT_VERSION", "EVENT"), ("EVIDENCE",), E),
        _spec("build_fact_matrix", "evidence", "Create explicit fact candidates and a sourced fact matrix.", {"fact_candidates": ARR_OBJ}, ("EVIDENCE", "DOCUMENT_VERSION"), ("FACT", "EVIDENCE"), E),
        _spec("build_evidence_matrix", "evidence", "Build a current evidence-to-fact matrix.", {}, ("FACT", "EVIDENCE"), ("EVIDENCE",), E),
        _spec("build_contradiction_matrix", "evidence", "Identify explicit value conflicts; do not choose truth.", {}, ("FACT", "EVIDENCE"), ("EVIDENCE",), E),
        _spec("check_cross_case_provenance", "evidence", "Verify that referenced evidence resolves only in this case.", {"record_ids": ARR_STR}, ("CASE_RECORDS",), (), R),

        _spec("plan_legal_research", "research", "Store a bounded current/historical legal research plan.", {"question_id": SHORT, "proposition": S, "jurisdiction": SHORT, "as_of_date": DATE, "authority_classes": ARR_STR}, ("LEGAL_QUESTION",), ("WORKFLOW_RUN",), L),
        _spec("retrieve_official_source", "research", "Retrieve only through a runtime-verified official source adapter.", {"source_id": SHORT, "url": URI}, ("CORE_SOURCE_REGISTRY",), ("SOURCE_SNAPSHOT", "BLOB"), L, timeout=20, retry=1, guards=("STRICT_SCHEMA", "CASE_ISOLATION", "SOURCE_ALLOWLIST", "SSRF_DENY", "NO_NEGATIVE_INFERENCE", "NO_EXTERNAL_ACTION")),
        _spec("store_source_snapshot", "research", "Verify and return an already stored immutable retrieved snapshot.", {"snapshot_id": SHORT}, ("SOURCE_SNAPSHOT",), (), L),
        _spec("map_authority_to_claim", "research", "Create an authority-to-claim mapping tied to a snapshot span.", {"snapshot_id": SHORT, "claim_id": SHORT, "authority_class": SHORT, "supporting_span": S, "relationship": SHORT}, ("SOURCE_SNAPSHOT",), ("AUTHORITY",), L),
        _spec("find_counter_authority", "research", "List counter/limiting authorities already present in the case.", {"claim_id": SHORT}, ("AUTHORITY",), (), R),

        _spec("citator_check", "citator", "Evaluate temporal, procedural, jurisdiction, span, rendition, and amendment state.", {"snapshot_id": SHORT, "authority_id": N_SHORT, "as_of_date": DATE, "event_date_fit": BOOL, "procedural_date_fit": BOOL, "jurisdiction_fit": BOOL, "span_supportive": BOOL, "amendment_status": SHORT, "historical": BOOL}, ("SOURCE_SNAPSHOT", "AUTHORITY"), ("CITATOR_RESULT",), L),
        _spec("temporal_validity_check", "citator", "Record an explicit temporal-fit check without inferring unknown amendment state.", {"snapshot_id": SHORT, "as_of_date": DATE, "event_date_fit": BOOL, "procedural_date_fit": BOOL}, ("SOURCE_SNAPSHOT",), ("CITATOR_RESULT",), L),
        _spec("claim_fit_check", "citator", "Record whether an exact source span supports a claim.", {"snapshot_id": SHORT, "claim_id": SHORT, "supporting_span": S, "span_supportive": BOOL}, ("SOURCE_SNAPSHOT",), ("CITATOR_RESULT",), L),
        _spec("jurisdiction_fit_check", "citator", "Record the asserted jurisdiction-fit result for Human/citator review.", {"snapshot_id": SHORT, "jurisdiction": SHORT, "jurisdiction_fit": BOOL}, ("SOURCE_SNAPSHOT",), ("CITATOR_RESULT",), L),

        _spec("resolve_procedure_state", "procedure", "Record a sourced procedural state and unresolved fields.", {"stage": SHORT, "role_status": SHORT, "known_events": ARR_STR, "unresolved_fields": ARR_STR, "source_record_ids": ARR_STR}, ("EVENT", "ROLE_AT_EVENT"), ("PROCEDURE_STATE",), L),
        _spec("resolve_venue", "procedure", "Record candidate venue analysis without pretending unresolved jurisdiction facts are known.", {"candidate_venues": ARR_STR, "selected_venue": N_SHORT, "basis": N_STR, "verified": BOOL, "source_record_ids": ARR_STR}, ("PROCEDURE_STATE", "AUTHORITY"), ("PROCEDURE_STATE",), L),
        _spec("calculate_deadline", "procedure", "Perform calendar arithmetic from an explicit service/trigger record; legal verification remains Pending.", {"trigger_date": DATE, "days": INT, "method": SHORT, "trigger_record_id": SHORT}, ("EVENT", "AUTHORITY"), ("DEADLINE",), L),
        _spec("record_service_trigger", "procedure", "Record the exact claimed service/trigger event and provenance.", {"trigger_date": DATE, "trigger_type": SHORT, "description": S, "source_record_ids": ARR_STR, "provenance": OBJ}, ("DOCUMENT_VERSION", "EVENT"), ("EVENT",), E),

        _spec("create_expert_question", "expert", "Create a bounded technical question that excludes ultimate legal liability.", {"discipline": SHORT, "question": S, "scope_limits": ARR_STR, "source_record_ids": ARR_STR}, ("EVIDENCE", "DOCUMENT_VERSION"), ("EXPERT_ITEM",), L),
        _spec("audit_expert_report", "expert", "Audit report structure, provenance, uncertainty, and overreach.", {"report_record_id": SHORT, "discipline": SHORT, "observations": ARR_STR, "method": N_STR, "measurements": ARR_OBJ, "uncertainties": ARR_STR, "technical_conclusions": ARR_STR, "legal_inferences": ARR_STR}, ("DOCUMENT_VERSION", "EVIDENCE"), ("EXPERT_ITEM",), L),
        _spec("check_expert_scope", "expert", "Flag ultimate-liability or unsupported specialist conclusions.", {"expert_item_id": SHORT, "conclusions": ARR_STR}, ("EXPERT_ITEM",), ("EXPERT_ITEM",), L),
        _spec("check_methodology_fields", "expert", "Check required observation/method/measurement/uncertainty/conclusion separation.", {"expert_item_id": SHORT, "fields": OBJ}, ("EXPERT_ITEM",), ("EXPERT_ITEM",), L),

        _spec("run_verified_calculation", "calculation", "Run a registered deterministic formula over provenance-verified inputs.", {"formula": SHORT, "inputs": ARR_OBJ, "units": SHORT, "precision": INT, "dependency_ids": ARR_STR}, ("CASE_RECORDS",), ("CALCULATION",), L),
        _spec("record_calculation_trace", "calculation", "Return the immutable formula/input hash/rounding trace for a calculation.", {"calculation_id": SHORT}, ("CALCULATION",), (), R),

        _spec("build_draft_plan", "draft", "Create an advisory draft plan tied to questions and workflows.", {"title": SHORT, "draft_type": SHORT, "question_ids": ARR_STR, "workflow_ids": ARR_STR, "outline": ARR_STR}, ("LEGAL_QUESTION", "CORE_WORKFLOW_REGISTRY"), ("DRAFT",), L),
        _spec("check_pre_draft_integrity", "draft", "Validate freshness, protected-core gates/edges, Citator and calculation states.", {"draft_plan_id": SHORT, "workflow_ids": ARR_STR, "completed_gates": ARR_STR, "completed_edges": ARR_STR, "citator_result_ids": ARR_STR, "calculation_ids": ARR_STR}, ("DRAFT", "CITATOR_RESULT", "CALCULATION", "CORE_WORKFLOW_REGISTRY"), ("DRAFT",), L),
        _spec("generate_advisory_draft", "draft", "Store an advisory draft only after pre-draft checks; definitive claims require affirmative Citator states.", {"draft_plan_id": SHORT, "text": S, "definitive_legal_claims": BOOL, "citator_result_ids": ARR_STR, "calculation_ids": ARR_STR}, ("DRAFT", "CITATOR_RESULT", "CALCULATION"), ("DRAFT",), L),
        _spec("invalidate_draft", "draft", "Explicitly stale a draft and preserve its history.", {"draft_id": SHORT, "reason": S}, ("DRAFT",), ("DRAFT",), E),

        _spec("create_incident", "diagnostics", "Record a typed runtime/security/integrity incident.", {"severity": SHORT, "category": SHORT, "summary": S, "affected_ids": ARR_STR}, ("CASE_RECORDS",), ("INCIDENT",), L),
        _spec("record_regression", "diagnostics", "Bind an incident/failure pattern to an executable regression test ID.", {"incident_id": N_SHORT, "test_id": SHORT, "status": SHORT, "evidence_hash": SHORT}, ("INCIDENT",), ("REGRESSION",), L),
        _spec("get_run_trace", "diagnostics", "Return privacy-minimized audit events for one run.", {"run_id": SHORT, "limit": INT}, ("RUN_TRACE",), (), R),
        _spec("explain_blocker", "diagnostics", "Return a safe explanation for a stored blocker or run status.", {"run_id": N_SHORT, "blocker_code": SHORT}, ("WORKFLOW_RUN", "INCIDENT"), (), R),

        _spec("request_human_review", "human", "Create a PENDING Human review request without fabricating a decision.", {"review_type": SHORT, "scope": S, "artifact_id": N_SHORT, "artifact_version": N_INT, "limitations": ARR_STR}, ("CASE_RECORDS",), ("HUMAN_REVIEW",), L),
        _spec("record_human_review", "human", "Record an explicit Human Reviewer decision and identity/class.", {"review_id": SHORT, "decision": {"type": "string", "enum": ["APPROVED", "REJECTED"]}, "reviewer_identity": SHORT, "reviewer_class": SHORT, "timestamp": SHORT, "limitations": ARR_STR}, ("HUMAN_REVIEW",), ("HUMAN_REVIEW",), H),
    ]
    catalog = {spec.tool_id: spec for spec in specs}
    if len(specs) != 58 or len(catalog) != 58:
        raise RuntimeError(f"tool catalog must contain exactly 58 unique tools, got {len(specs)}/{len(catalog)}")
    return catalog


TOOL_CATALOG = build_tool_catalog()


def export_tool_registry() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "runtime_version": RUNTIME_VERSION,
        "tool_contract_baseline_version": TOOL_CONTRACT_BASELINE_VERSION,
        "tool_count": len(TOOL_CATALOG),
        "tools": [TOOL_CATALOG[key].as_dict() for key in sorted(TOOL_CATALOG)],
    }
