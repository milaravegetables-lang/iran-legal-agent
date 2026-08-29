from __future__ import annotations

import re
from typing import Any
from matter_topology import matter_topology_contract, validate_topology_binding

PROTOCOL = "intelligent-case-ingest/1"
DISPOSITIONS = {"EXISTING_CASE", "NEW_CASE", "UNRESOLVED", "NOT_RELEVANT"}
STATEMENT_TYPES = {
    "CLIENT_STATEMENT",
    "OPPOSING_PARTY_STATEMENT",
    "WITNESS_STATEMENT",
    "EXPERT_OPINION",
    "COURT_FINDING",
}
STATEMENT_VERIFICATION = "ATTRIBUTED_NOT_ESTABLISHED"

DOCUMENT_CATEGORIES = {
    "COURT_JUDGMENT": ("02-Court-Documents", "Judgments"),
    "COURT_NOTIFICATION": ("02-Court-Documents", "Notifications"),
    "PETITION": ("02-Court-Documents", "Petitions"),
    "COURT_ORDER": ("02-Court-Documents", "Orders"),
    "EVIDENCE_DOCUMENT": ("03-Evidence", "Documents"),
    "IMAGE": ("03-Evidence", "Images"),
    "AUDIO_VIDEO": ("03-Evidence", "Audio-Video"),
    "DIGITAL_EVIDENCE": ("03-Evidence", "Digital-Evidence"),
    "EXPERT_REPORT": ("04-Expert-Reports",),
    "PLEADING_FILED": ("05-Pleadings", "Filed"),
    "PLEADING_DRAFT": ("05-Pleadings", "Drafts"),
    "CORRESPONDENCE": ("06-Correspondence",),
    "OTHER": ("09-Immutable-Archive", "Other"),
}


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def case_ingest_contract() -> dict[str, Any]:
    return {
        "protocol": PROTOCOL,
        "dispositions": sorted(DISPOSITIONS),
        "document_categories": {k: list(v) for k, v in DOCUMENT_CATEGORIES.items()},
        "statement_types": sorted(STATEMENT_TYPES),
        "statement_verification_status": STATEMENT_VERIFICATION,
        "archive_number_format": "IRL-YYYY-NNNNNN",
        "machine_case_id_is_stable": True,
        "raw_bytes_must_be_preserved": True,
        "successful_raw_intake_destination": "INBOX/PROCESSED",
        "unresolved_raw_intake_destination": "INBOX/UNRESOLVED",
        "ambiguous_assignment_must_not_mutate_case": True,
        "snapshot_hash_binding_required": True,
        "established_fact_promotion_allowed": False,
        "matter_topology_binding_required_for_case_dispositions": True,
        "matter_topology_contract": matter_topology_contract(),
    }


def validate_ingest_decision(decision: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(decision, dict):
        return ["INGEST_DECISION_OBJECT_REQUIRED"]
    if decision.get("protocol") != PROTOCOL:
        errors.append("INGEST_PROTOCOL_INVALID")
    if not _nonempty(decision.get("source_relative_path")):
        errors.append("INGEST_SOURCE_RELATIVE_PATH_REQUIRED")
    snapshot_id = decision.get("snapshot_id")
    if not isinstance(snapshot_id, str) or not re.fullmatch(r"SNAP-[A-F0-9]{12}", snapshot_id):
        errors.append("INGEST_SNAPSHOT_ID_INVALID")
    snapshot_sha = decision.get("snapshot_sha256")
    if not isinstance(snapshot_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", snapshot_sha):
        errors.append("INGEST_SNAPSHOT_SHA256_INVALID")
    disposition = decision.get("disposition")
    if disposition not in DISPOSITIONS:
        errors.append("INGEST_DISPOSITION_INVALID")
    if not _nonempty(decision.get("reason")):
        errors.append("INGEST_REASON_REQUIRED")

    if disposition == "EXISTING_CASE":
        if not _nonempty(decision.get("case_id")):
            errors.append("INGEST_EXISTING_CASE_ID_REQUIRED")
        if decision.get("new_case") is not None:
            errors.append("INGEST_EXISTING_CASE_NEW_CASE_FORBIDDEN")
    elif disposition == "NEW_CASE":
        new_case = decision.get("new_case")
        if not isinstance(new_case, dict):
            errors.append("INGEST_NEW_CASE_OBJECT_REQUIRED")
        else:
            if not _nonempty(new_case.get("display_name")):
                errors.append("INGEST_NEW_CASE_DISPLAY_NAME_REQUIRED")
            for field in ("aliases", "parties"):
                if field in new_case and not isinstance(new_case.get(field), list):
                    errors.append("INGEST_NEW_CASE_" + field.upper() + "_LIST_REQUIRED")
        if decision.get("case_id") is not None:
            errors.append("INGEST_NEW_CASE_EXISTING_ID_FORBIDDEN")
    elif disposition in {"UNRESOLVED", "NOT_RELEVANT"}:
        if decision.get("case_id") is not None or decision.get("new_case") is not None:
            errors.append("INGEST_NONCASE_BINDING_FORBIDDEN")

    active = disposition in {"EXISTING_CASE", "NEW_CASE"}
    topology = decision.get("topology")
    if active:
        if not isinstance(topology, dict):
            errors.append("INGEST_TOPOLOGY_BINDING_REQUIRED")
        else:
            errors.extend("INGEST_" + x for x in validate_topology_binding(topology))
    elif topology is not None:
        errors.append("INGEST_NONCASE_TOPOLOGY_FORBIDDEN")
    category = decision.get("document_category")
    if active and category not in DOCUMENT_CATEGORIES:
        errors.append("INGEST_DOCUMENT_CATEGORY_INVALID")
    if active and not _nonempty(decision.get("document_title")):
        errors.append("INGEST_DOCUMENT_TITLE_REQUIRED")

    statements = decision.get("statements", [])
    if not isinstance(statements, list):
        errors.append("INGEST_STATEMENTS_LIST_REQUIRED")
        statements = []
    if not active and statements:
        errors.append("INGEST_NONCASE_STATEMENTS_FORBIDDEN")

    for idx, statement in enumerate(statements):
        prefix = f"INGEST_STATEMENT_{idx}"
        if not isinstance(statement, dict):
            errors.append(prefix + "_OBJECT_REQUIRED")
            continue
        if statement.get("statement_type") not in STATEMENT_TYPES:
            errors.append(prefix + "_TYPE_INVALID")
        if not (_nonempty(statement.get("speaker_name")) or _nonempty(statement.get("party_id"))):
            errors.append(prefix + "_SPEAKER_REQUIRED")
        if not _nonempty(statement.get("text")):
            errors.append(prefix + "_TEXT_REQUIRED")
        if statement.get("verification_status") not in {None, STATEMENT_VERIFICATION}:
            errors.append(prefix + "_VERIFICATION_PROMOTION_FORBIDDEN")
        anchor = statement.get("source_anchor")
        if not isinstance(anchor, dict):
            errors.append(prefix + "_SOURCE_ANCHOR_REQUIRED")
            continue
        if anchor.get("snapshot_id") != snapshot_id:
            errors.append(prefix + "_SNAPSHOT_ID_MISMATCH")
        if anchor.get("snapshot_sha256") != snapshot_sha:
            errors.append(prefix + "_SNAPSHOT_SHA256_MISMATCH")
        if not _nonempty(anchor.get("locator")):
            errors.append(prefix + "_LOCATOR_REQUIRED")
        forbidden = {"ESTABLISHED_FACT", "PROVEN", "VERIFIED_TRUE"}
        if any(statement.get(k) is True for k in ("established", "proven")) or statement.get("verification_status") in forbidden:
            errors.append(prefix + "_ESTABLISHED_FACT_PROMOTION_FORBIDDEN")
    return errors
