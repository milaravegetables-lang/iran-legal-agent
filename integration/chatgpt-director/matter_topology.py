from __future__ import annotations

import re
from typing import Any

PROTOCOL = "matter-proceeding-topology/1"
ENTITY_TYPES = {"PERSON", "ORGANIZATION", "PUBLIC_BODY", "OTHER"}
MATTER_MODES = {"NEW", "EXISTING"}
PROCEEDING_MODES = {"NEW", "EXISTING"}
PROCEEDING_TYPES = {
    "CRIMINAL", "CIVIL", "APPEAL", "ENFORCEMENT",
    "JUDGE_DISCIPLINE", "ADMINISTRATIVE", "MILITARY", "OTHER",
}
ROLE_CODES = {
    "COMPLAINANT", "ACCUSED", "PLAINTIFF", "DEFENDANT",
    "APPELLANT", "RESPONDENT", "JUDGMENT_CREDITOR", "JUDGMENT_DEBTOR",
    "DISCIPLINARY_COMPLAINANT", "SUBJECT_JUDGE", "WITNESS", "EXPERT", "OTHER",
}
RELATION_TYPES = {
    "DERIVED_FROM", "APPEAL_OF", "ENFORCEMENT_OF",
    "DISCIPLINARY_COMPLAINT_FROM", "SAME_UNDERLYING_FACTS",
    "RECIPROCAL_TO", "RELATED_TO",
}


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def matter_topology_contract() -> dict[str, Any]:
    return {
        "protocol": PROTOCOL,
        "entity_types": sorted(ENTITY_TYPES),
        "proceeding_types": sorted(PROCEEDING_TYPES),
        "role_codes": sorted(ROLE_CODES),
        "relation_types": sorted(RELATION_TYPES),
        "role_is_proceeding_scoped": True,
        "entity_role_storage_forbidden": True,
        "same_entity_may_have_different_roles_across_proceedings": True,
        "matter_is_parent_of_related_proceedings": True,
        "case_archive_remains_canonical_document_store": True,
        "cross_proceeding_document_reference_supported": True,
        "automatic_name_only_entity_merge_forbidden": True,
    }


def _validate_entity_ref(value: Any, prefix: str, errors: list[str]) -> None:
    if not isinstance(value, dict):
        errors.append(prefix + ":OBJECT_REQUIRED")
        return
    mode = value.get("mode")
    if mode == "EXISTING":
        if not _nonempty(value.get("entity_id")):
            errors.append(prefix + ":EXISTING_ID_REQUIRED")
        if value.get("new_entity") is not None:
            errors.append(prefix + ":NEW_ENTITY_FORBIDDEN")
    elif mode == "NEW":
        entity = value.get("new_entity")
        if not isinstance(entity, dict):
            errors.append(prefix + ":NEW_ENTITY_REQUIRED")
            return
        if entity.get("entity_type") not in ENTITY_TYPES:
            errors.append(prefix + ":ENTITY_TYPE_INVALID")
        if not _nonempty(entity.get("canonical_name")):
            errors.append(prefix + ":CANONICAL_NAME_REQUIRED")
        if "aliases" in entity and not isinstance(entity.get("aliases"), list):
            errors.append(prefix + ":ALIASES_LIST_REQUIRED")
    else:
        errors.append(prefix + ":MODE_INVALID")


def validate_topology_binding(binding: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(binding, dict):
        return ["TOPOLOGY_BINDING_OBJECT_REQUIRED"]
    if binding.get("protocol") != PROTOCOL:
        errors.append("TOPOLOGY_PROTOCOL_INVALID")

    matter = binding.get("matter")
    if not isinstance(matter, dict):
        errors.append("TOPOLOGY_MATTER_OBJECT_REQUIRED")
    else:
        mode = matter.get("mode")
        if mode == "EXISTING":
            if not _nonempty(matter.get("matter_id")):
                errors.append("TOPOLOGY_EXISTING_MATTER_ID_REQUIRED")
            if matter.get("new_matter") is not None:
                errors.append("TOPOLOGY_EXISTING_MATTER_NEW_FORBIDDEN")
        elif mode == "NEW":
            new_matter = matter.get("new_matter")
            if not isinstance(new_matter, dict):
                errors.append("TOPOLOGY_NEW_MATTER_OBJECT_REQUIRED")
            else:
                if not _nonempty(new_matter.get("title")):
                    errors.append("TOPOLOGY_NEW_MATTER_TITLE_REQUIRED")
                if "aliases" in new_matter and not isinstance(new_matter.get("aliases"), list):
                    errors.append("TOPOLOGY_NEW_MATTER_ALIASES_LIST_REQUIRED")
        else:
            errors.append("TOPOLOGY_MATTER_MODE_INVALID")

    proceeding = binding.get("proceeding")
    if not isinstance(proceeding, dict):
        errors.append("TOPOLOGY_PROCEEDING_OBJECT_REQUIRED")
        return errors
    mode = proceeding.get("mode")
    if mode == "EXISTING":
        if not _nonempty(proceeding.get("proceeding_id")):
            errors.append("TOPOLOGY_EXISTING_PROCEEDING_ID_REQUIRED")
        if proceeding.get("new_proceeding") is not None:
            errors.append("TOPOLOGY_EXISTING_PROCEEDING_NEW_FORBIDDEN")
        return errors
    if mode != "NEW":
        errors.append("TOPOLOGY_PROCEEDING_MODE_INVALID")
        return errors
    newp = proceeding.get("new_proceeding")
    if not isinstance(newp, dict):
        errors.append("TOPOLOGY_NEW_PROCEEDING_OBJECT_REQUIRED")
        return errors
    if newp.get("proceeding_type") not in PROCEEDING_TYPES:
        errors.append("TOPOLOGY_PROCEEDING_TYPE_INVALID")
    if not _nonempty(newp.get("title")):
        errors.append("TOPOLOGY_PROCEEDING_TITLE_REQUIRED")
    if not _nonempty(newp.get("status")):
        errors.append("TOPOLOGY_PROCEEDING_STATUS_REQUIRED")
    nums = newp.get("external_case_numbers", [])
    if not isinstance(nums, list) or not all(_nonempty(x) for x in nums):
        errors.append("TOPOLOGY_EXTERNAL_CASE_NUMBERS_INVALID")

    participants = newp.get("participants")
    if not isinstance(participants, list) or not participants:
        errors.append("TOPOLOGY_PARTICIPANTS_REQUIRED")
        participants = []
    for idx, item in enumerate(participants):
        prefix = f"TOPOLOGY_PARTICIPANT_{idx}"
        if not isinstance(item, dict):
            errors.append(prefix + ":OBJECT_REQUIRED")
            continue
        _validate_entity_ref(item.get("entity"), prefix + ":ENTITY", errors)
        if item.get("role_code") not in ROLE_CODES:
            errors.append(prefix + ":ROLE_CODE_INVALID")
        if not _nonempty(item.get("role_label")):
            errors.append(prefix + ":ROLE_LABEL_REQUIRED")

    relations = newp.get("relations", [])
    if not isinstance(relations, list):
        errors.append("TOPOLOGY_RELATIONS_LIST_REQUIRED")
        relations = []
    for idx, rel in enumerate(relations):
        prefix = f"TOPOLOGY_RELATION_{idx}"
        if not isinstance(rel, dict):
            errors.append(prefix + ":OBJECT_REQUIRED")
            continue
        if rel.get("relation_type") not in RELATION_TYPES:
            errors.append(prefix + ":TYPE_INVALID")
        if not _nonempty(rel.get("target_proceeding_id")):
            errors.append(prefix + ":TARGET_REQUIRED")
        if not _nonempty(rel.get("reason")):
            errors.append(prefix + ":REASON_REQUIRED")

    refs = newp.get("trigger_document_refs", [])
    if not isinstance(refs, list):
        errors.append("TOPOLOGY_TRIGGER_DOCUMENT_REFS_LIST_REQUIRED")
        refs = []
    for idx, ref in enumerate(refs):
        prefix = f"TOPOLOGY_TRIGGER_DOCUMENT_{idx}"
        if not isinstance(ref, dict):
            errors.append(prefix + ":OBJECT_REQUIRED")
            continue
        if not _nonempty(ref.get("case_id")):
            errors.append(prefix + ":CASE_ID_REQUIRED")
        if not _nonempty(ref.get("document_id")):
            errors.append(prefix + ":DOCUMENT_ID_REQUIRED")
        if not _nonempty(ref.get("reason")):
            errors.append(prefix + ":REASON_REQUIRED")
    return errors
