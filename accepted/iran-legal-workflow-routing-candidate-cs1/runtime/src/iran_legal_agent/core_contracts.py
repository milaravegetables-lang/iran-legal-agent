"""Strict versioned projections into the byte-verified protected Legal Core."""
from __future__ import annotations

import hashlib
import re
from typing import Any

from .models import CitatorState, RecordEnvelope


CORE_CONTRACT_SCHEMA_VERSION = "2.0.0-rc2"
_CORE_ID = re.compile(r"^[A-Z][A-Z0-9-]{2,63}$")


def _contract_id(prefix: str, raw: str) -> str:
    candidate = raw.upper().replace("_", "-")
    if candidate.startswith(prefix + "-") and _CORE_ID.fullmatch(candidate):
        return candidate[:64]
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24].upper()
    return f"{prefix}-{digest}"


def _source_access_status(payload: dict[str, Any]) -> str:
    retrieval_status = str(payload.get("retrieval_status", ""))
    if "UNAVAILABLE" in retrieval_status or "FAILED" in retrieval_status:
        return "Unavailable"
    if payload.get("rendition_complete") is True:
        return "Complete"
    return "Partial"


def source_snapshot_contract(case_id: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    identity = payload.get("document_identity") if isinstance(payload.get("document_identity"), dict) else {}
    metadata = payload.get("retrieval_metadata") if isinstance(payload.get("retrieval_metadata"), dict) else {}
    headers = metadata.get("response_headers") if isinstance(metadata.get("response_headers"), dict) else {}
    temporal_version = headers.get("last_modified") or headers.get("etag") or payload.get("retrieved_at")
    return {
        "schema_version": CORE_CONTRACT_SCHEMA_VERSION,
        "source_snapshot_id": _contract_id("SNAPSHOT", record_id),
        "case_id": _contract_id("CASE", case_id),
        "adapter_id": _contract_id("SA", str(payload.get("source_id", "unknown"))),
        "official_url": str(payload.get("source_url", "unavailable")),
        "retrieved_at": str(payload.get("retrieved_at", "unavailable")),
        "content_hash": str(payload.get("content_sha256", "")),
        "temporal_version": str(temporal_version or "unverified-temporal-version"),
        "span": str(identity.get("span_key") or "UNVERIFIED-SPAN"),
        "access_status": _source_access_status(payload),
    }


def authority_contract(
    record_id: str,
    snapshot: RecordEnvelope,
    payload: dict[str, Any],
) -> dict[str, Any]:
    snapshot_contract = snapshot.payload.get("core_contract")
    if not isinstance(snapshot_contract, dict):
        snapshot_contract = source_snapshot_contract(snapshot.case_id, snapshot.record_id, snapshot.payload)
    identity = snapshot.payload.get("document_identity") if isinstance(snapshot.payload.get("document_identity"), dict) else {}
    authority_class = str(payload.get("authority_class") or payload.get("authority_type") or "unverified-authority")
    exact_span = str(payload.get("supporting_span") or payload.get("exact_span") or identity.get("span_key") or "UNVERIFIED-SPAN")
    verified = payload.get("relation_verification_status") == "VERIFIED_BY_AUTHORIZED_REVIEW"
    return {
        "schema_version": CORE_CONTRACT_SCHEMA_VERSION,
        "authority_id": _contract_id("AUTH", record_id),
        "source_snapshot_id": str(snapshot_contract["source_snapshot_id"]),
        "authority_type": authority_class,
        "issuing_body": str(snapshot.payload.get("source_id") or "unverified-issuing-body"),
        "identifier": str(identity.get("stable_document_key") or snapshot.record_id),
        "temporal_status": "Current" if verified else "Unverified",
        "rank": authority_class,
        "exact_span": exact_span,
        "status": "Usable" if verified else "Limited",
    }


def citator_result_contract(
    record_id: str,
    case_id: str,
    authority_id: str | None,
    state: CitatorState,
    *,
    relation_verified: bool,
) -> dict[str, Any]:
    authority_contract_id = _contract_id("AUTH", authority_id or f"missing:{record_id}")
    relation_id = _contract_id("AUTHEDGE", f"{record_id}:{authority_id or 'missing'}")
    affirmative = state in {CitatorState.VALID_CURRENT, CitatorState.VALID_HISTORICAL}
    blocked = state in {CitatorState.INCOMPLETE_RENDERING, CitatorState.OFFICIAL_SOURCE_UNAVAILABLE}
    return {
        "schema_version": CORE_CONTRACT_SCHEMA_VERSION,
        "citator_result_id": _contract_id("CITATOR", record_id),
        "case_id": _contract_id("CASE", case_id),
        "authority_id": authority_contract_id,
        "candidate_relation_ids": [relation_id] if authority_id else [],
        "verified_relation_ids": [relation_id] if relation_verified and affirmative else [],
        "counter_authority_ids": [],
        "status": "Complete" if affirmative else "Blocked" if blocked else "Partial",
    }

