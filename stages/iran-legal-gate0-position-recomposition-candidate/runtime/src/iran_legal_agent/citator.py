"""Claim-fit, temporal, jurisdiction, and affirmative-state Citator mechanics."""
from __future__ import annotations

from datetime import date
from typing import Any
import uuid

from .core_adapter import LegalCoreAdapter
from .core_contracts import citator_result_contract
from .errors import ValidationError
from .freshness import current_freshness_binding
from .models import CitatorState, RecordState, RecordType
from .repository import CaseRepository


AFFIRMATIVE_STATES = {CitatorState.VALID_CURRENT, CitatorState.VALID_HISTORICAL}


class CitatorEngine:
    def __init__(self, repository: CaseRepository, core: LegalCoreAdapter) -> None:
        self.repository = repository
        self.core = core

    def evaluate(
        self,
        case_id: str,
        snapshot_id: str,
        *,
        authority_id: str | None,
        as_of_date: str,
        event_date_fit: bool,
        procedural_date_fit: bool,
        jurisdiction_fit: bool,
        span_supportive: bool,
        amendment_status: str,
        historical: bool,
    ) -> dict[str, Any]:
        try:
            date.fromisoformat(as_of_date)
        except ValueError as exc:
            raise ValidationError("CITATOR_DATE_INVALID", "as_of_date must be an ISO date") from exc
        snapshot = self.repository.get_record(case_id, snapshot_id)
        if snapshot.record_type is not RecordType.SOURCE_SNAPSHOT:
            raise ValidationError("CITATOR_INPUT_INVALID", "snapshot_id is not a source snapshot")
        payload = snapshot.payload
        authority = self.repository.get_record(case_id, authority_id) if authority_id else None
        authority_verified = bool(
            authority
            and authority.record_type is RecordType.AUTHORITY
            and authority.state is RecordState.CURRENT
            and authority.payload.get("snapshot_id") == snapshot_id
            and authority.payload.get("relation_verification_status") == "VERIFIED_BY_AUTHORIZED_REVIEW"
        )
        submitted_facts = {
            "as_of_date": as_of_date,
            "event_date_fit": event_date_fit,
            "procedural_date_fit": procedural_date_fit,
            "jurisdiction_fit": jurisdiction_fit,
            "span_supportive": span_supportive,
            "amendment_status": amendment_status,
            "historical": historical,
        }
        authority_facts_verified = bool(
            authority_verified and authority.payload.get("verified_citator_facts") == submitted_facts
        )
        adapter = payload.get("adapter_verification", {})
        current_source_verified = bool(
            adapter.get("official_identity") == "VERIFIED"
            and adapter.get("runtime_access") == "VERIFIED"
            and str(adapter.get("public_access", "")).startswith("VERIFIED")
            and str(adapter.get("document_retrieval", "")).startswith("VERIFIED")
        )
        historical_source_verified = bool(
            current_source_verified and str(adapter.get("historical_access", "")).startswith("VERIFIED")
        )
        manifest = payload.get("rendition_manifest", {})
        rendition_complete = bool(
            payload.get("rendition_complete") is True
            and isinstance(manifest, dict)
            and manifest.get("complete") is True
            and manifest.get("status") == "COMPLETE"
        )
        freshness_watch = None if historical else current_freshness_binding(self.repository, case_id, snapshot_id)
        if payload.get("synthetic_fixture"):
            state = CitatorState.UNVERIFIED
        elif not rendition_complete:
            state = CitatorState.INCOMPLETE_RENDERING
        elif not current_source_verified or (historical and not historical_source_verified):
            state = CitatorState.OFFICIAL_SOURCE_UNAVAILABLE
        elif not historical and freshness_watch is None:
            state = CitatorState.UNVERIFIED
        elif not jurisdiction_fit:
            state = CitatorState.JURISDICTION_MISMATCH
        elif not span_supportive:
            state = CitatorState.SPAN_NOT_SUPPORTIVE
        elif not event_date_fit:
            state = CitatorState.EVENT_DATE_MISMATCH
        elif not procedural_date_fit:
            state = CitatorState.PROCEDURAL_DATE_MISMATCH
        elif not authority_facts_verified:
            state = CitatorState.UNVERIFIED
        elif amendment_status == "repealed":
            state = CitatorState.REPEALED
        elif amendment_status == "superseded":
            state = CitatorState.SUPERSEDED
        elif amendment_status == "partially_amended":
            state = CitatorState.PARTIALLY_AMENDED
        elif amendment_status != "verified_current":
            state = CitatorState.UNVERIFIED
        else:
            state = CitatorState.VALID_HISTORICAL if historical else CitatorState.VALID_CURRENT
        record_id = "citator_result_" + uuid.uuid4().hex
        current_law_evidence = {
            "as_of": (
                freshness_watch.payload.get("as_of")
                if freshness_watch is not None
                else payload.get("retrieved_at")
            ),
            "snapshot_id": snapshot_id,
            "content_sha256": payload.get("content_sha256"),
            "source_role": (
                freshness_watch.payload.get("source_role")
                if freshness_watch is not None
                else "SYNTHETIC_TEST_ONLY" if payload.get("synthetic_fixture") is True else "OFFICIAL_PRIMARY_SOURCE"
            ),
            "freshness_sla": freshness_watch.payload.get("freshness_sla") if freshness_watch is not None else None,
            "blocker": None if historical or freshness_watch is not None else "NO_CURRENT_EXACT_FRESHNESS_BINDING",
        }
        result_payload = {
            "snapshot_id": snapshot_id,
            "authority_id": authority_id,
            "as_of_date": as_of_date,
            "event_date_fit": event_date_fit,
            "procedural_date_fit": procedural_date_fit,
            "jurisdiction_fit": jurisdiction_fit,
            "span_supportive": span_supportive,
            "amendment_status": amendment_status,
            "citator_status": state.value,
            "affirmative": state in AFFIRMATIVE_STATES,
            "freshness_watch_id": freshness_watch.record_id if freshness_watch else None,
            "freshness_verified_for_current_use": freshness_watch is not None,
            "current_law_evidence": current_law_evidence,
        }
        result_payload["core_contract"] = self.core.validate_contract(
            "citator-result",
            citator_result_contract(
                record_id,
                case_id,
                authority_id,
                state,
                relation_verified=authority_facts_verified,
            ),
        )
        record = self.repository.create_record(
            case_id,
            RecordType.CITATOR_RESULT,
            result_payload,
            {"source": "citator-engine", "snapshot_id": snapshot_id},
            status=state.value,
            state=RecordState.CURRENT if state in AFFIRMATIVE_STATES else RecordState.PENDING,
            record_id=record_id,
            dependencies=[
                (snapshot_id, "SNAPSHOT->CITATOR-STATE"),
                *([(authority_id, "AUTHORITY->CITATOR")] if authority_id else []),
                *([(freshness_watch.record_id, "SOURCE_WATCH->CITATOR")] if freshness_watch else []),
            ],
        )
        return record.model_dump(mode="json")

    def current_states(self, case_id: str) -> list[CitatorState]:
        return [
            CitatorState(record.payload.get("citator_status", CitatorState.UNVERIFIED.value))
            for record in self.repository.list_records(case_id, RecordType.CITATOR_RESULT, include_stale=False)
        ]

    def affirmative_snapshot_ids(self, case_id: str, claim_id: str) -> set[str]:
        """Return affirmative snapshots whose authorized relation targets this exact claim."""
        snapshot_ids: set[str] = set()
        for result in self.repository.list_records(case_id, RecordType.CITATOR_RESULT, include_stale=False):
            if result.state is not RecordState.CURRENT or result.payload.get("affirmative") is not True:
                continue
            authority_id = result.payload.get("authority_id")
            if not isinstance(authority_id, str):
                continue
            authority = self.repository.get_record(case_id, authority_id)
            if (
                authority.record_type is RecordType.AUTHORITY
                and authority.state is RecordState.CURRENT
                and authority.payload.get("claim_id") == claim_id
                and authority.payload.get("relation_verification_status") == "VERIFIED_BY_AUTHORIZED_REVIEW"
                and authority.payload.get("snapshot_id") == result.payload.get("snapshot_id")
            ):
                snapshot_ids.add(str(result.payload["snapshot_id"]))
        return snapshot_ids
