"""Bounded, fail-closed freshness controls for legal-source snapshots.

This module deliberately does not fetch a network resource, schedule a daemon,
or promote a changed legal text.  It records what a separately qualified source
adapter observed, binds that observation to case artifacts, and makes changed or
incomplete source material stale until the normal source/Citator/Human gates run.
"""
from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .document_identity import document_identity_sha256, normalize_document_identity
from .errors import ValidationError
from .models import RecordEnvelope, RecordState, RecordType
from .repository import CaseRepository, now_iso, sha_json


_DOCUMENT_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{3,127}$")
_CURRENT = "CURRENT_WITHIN_WINDOW"
_PENDING = "PENDING_ADAPTER_QUALIFICATION"
_DUE = "DUE_FOR_CHECK"
_INCOMPLETE = "INCOMPLETE_RENDERING"
_CHANGE = "CHANGE_DETECTED_REVIEW_REQUIRED"
_MAX_WATCHES_PER_CASE = 512
_MAX_OBSERVED_SNAPSHOTS = 256
_DEFAULT_FUTURE_SKEW_SECONDS = 300


def _parse_iso(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError) as exc:
        raise ValidationError("SOURCE_FRESHNESS_TIME_INVALID", "freshness timestamps must be ISO-8601 values") from exc
    if parsed.tzinfo is None:
        raise ValidationError("SOURCE_FRESHNESS_TIME_INVALID", "freshness timestamps must include a UTC offset")
    return parsed.astimezone(UTC)


def _source_host(snapshot: RecordEnvelope) -> str:
    url = snapshot.payload.get("source_url")
    parsed = urlparse(url) if isinstance(url, str) else None
    host = (parsed.hostname or "").lower() if parsed else ""
    if not host:
        raise ValidationError("SOURCE_DOCUMENT_IDENTITY_INVALID", "source snapshot has no valid source host")
    return host


def _complete_rendition(snapshot: RecordEnvelope) -> bool:
    manifest = snapshot.payload.get("rendition_manifest", {})
    return bool(
        snapshot.payload.get("rendition_complete") is True
        and isinstance(manifest, dict)
        and manifest.get("complete") is True
        and manifest.get("status") == "COMPLETE"
    )


def _live_qualified(snapshot: RecordEnvelope) -> bool:
    adapter = snapshot.payload.get("adapter_verification", {})
    if snapshot.payload.get("synthetic_fixture") is True or not isinstance(adapter, dict):
        return False
    return bool(
        adapter.get("official_identity") == "VERIFIED"
        and adapter.get("runtime_access") == "VERIFIED"
        and str(adapter.get("public_access", "")).startswith("VERIFIED")
        and str(adapter.get("document_retrieval", "")).startswith("VERIFIED")
    )


def _snapshot_identity(snapshot: RecordEnvelope) -> tuple[dict[str, Any], str]:
    raw = snapshot.payload.get("document_identity")
    if not isinstance(raw, dict):
        raise ValidationError("SOURCE_DOCUMENT_IDENTITY_INVALID", "source snapshot lacks strict document identity")
    normalized = normalize_document_identity(
        raw,
        expected_source_id=str(snapshot.payload.get("source_id", "")),
        expected_locator=str(snapshot.payload.get("source_url", "")),
    )
    digest = document_identity_sha256(normalized)
    declared = snapshot.payload.get("document_identity_sha256")
    if declared is not None and declared != digest:
        raise ValidationError("SOURCE_DOCUMENT_IDENTITY_INVALID", "source snapshot document identity hash is inconsistent")
    return normalized, digest


def current_freshness_binding(
    repository: CaseRepository,
    case_id: str,
    snapshot_id: str,
    *,
    observed_at: str | None = None,
) -> RecordEnvelope | None:
    """Return a live-qualified current watch for identical source bytes only.

    This is intentionally a narrow proof: it says that the bytes had a recent,
    complete, qualified observation.  It does not establish a legal effect,
    precedence, amendment relation, or the correctness of a legal conclusion.
    """
    snapshot = repository.get_record(case_id, snapshot_id)
    if snapshot.record_type is not RecordType.SOURCE_SNAPSHOT:
        raise ValidationError("SOURCE_SNAPSHOT_INVALID", "snapshot_id is not a source snapshot")
    now = _parse_iso(observed_at or now_iso())
    identity, identity_hash = _snapshot_identity(snapshot)
    watches = repository.list_records(
        case_id,
        RecordType.SOURCE_WATCH,
        include_stale=False,
        limit=_MAX_WATCHES_PER_CASE + 1,
    )
    if len(watches) > _MAX_WATCHES_PER_CASE:
        raise ValidationError("SOURCE_WATCH_LIMIT", "source watch lookup exceeded its safety bound")
    for watch in watches:
        payload = watch.payload
        if watch.state is not RecordState.CURRENT or watch.status != _CURRENT:
            continue
        # Freshness proof is bound to exact observed snapshot lineage.
        observed_snapshot_ids = payload.get("observed_snapshot_ids")
        if (
            not isinstance(observed_snapshot_ids, list)
            or snapshot.record_id not in observed_snapshot_ids
            or payload.get("document_identity_sha256") != identity_hash
            or payload.get("source_id") != identity["source_id"]
            or payload.get("document_key") != identity["stable_document_key"]
            or payload.get("canonical_locator") != identity["canonical_locator"]
            or payload.get("active_content_sha256") != snapshot.payload.get("content_sha256")
        ):
            continue
        due = payload.get("next_check_due_at")
        if not isinstance(due, str) or _parse_iso(due) < now:
            continue
        return watch
    return None


class SourceFreshnessEngine:
    """Case-scoped source observation and dependency-invalidation boundary."""

    def __init__(self, repository: CaseRepository, policy_path: Path) -> None:
        self.repository = repository
        if policy_path.is_symlink() or not policy_path.is_file():
            raise ValidationError("SOURCE_FRESHNESS_POLICY_MISSING", "source-freshness policy is unavailable")
        try:
            policy = json.loads(policy_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "source-freshness policy is unreadable") from exc
        if policy.get("schema_version") != 1 or policy.get("runtime_network_fetch_enabled") is not False:
            raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "policy must explicitly keep runtime network fetching disabled")
        if policy.get("automatic_legal_effect_promotion") is not False or policy.get("automatic_conclusion_rewrite") is not False:
            raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "policy must explicitly deny automatic legal-effect promotion")
        tiers = policy.get("tiers")
        if not isinstance(tiers, dict) or not tiers:
            raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "policy must define one or more freshness tiers")
        for name, value in tiers.items():
            if not isinstance(name, str) or not isinstance(value, dict):
                raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "freshness tiers are invalid")
            hours = value.get("max_snapshot_age_hours")
            if not isinstance(hours, int) or not 1 <= hours <= 24 * 366:
                raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "tier max_snapshot_age_hours is out of bounds")
            if not isinstance(value.get("check_before_consequential_current_law_use"), bool):
                raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "tier consequential-use setting is required")
        limits = policy.get("limits", {})
        if not isinstance(limits, dict) or not isinstance(limits.get("max_bound_dependents"), int):
            raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "freshness dependency limit is required")
        maximum = int(limits["max_bound_dependents"])
        if not 1 <= maximum <= 1_000:
            raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "freshness dependency limit is out of bounds")
        future_skew = limits.get("max_future_clock_skew_seconds", _DEFAULT_FUTURE_SKEW_SECONDS)
        if not isinstance(future_skew, int) or not 0 <= future_skew <= 900:
            raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "future clock skew limit is out of bounds")
        observed_limit = limits.get("max_observed_snapshots_per_watch", _MAX_OBSERVED_SNAPSHOTS)
        if not isinstance(observed_limit, int) or not 2 <= observed_limit <= 1_000:
            raise ValidationError("SOURCE_FRESHNESS_POLICY_INVALID", "observation history limit is out of bounds")
        self.policy = policy
        self.tiers: dict[str, dict[str, Any]] = tiers
        self.max_bound_dependents = maximum
        self.max_future_clock_skew_seconds = future_skew
        self.max_observed_snapshots = observed_limit

    @property
    def runtime_network_fetch_enabled(self) -> bool:
        return False

    @property
    def automatic_legal_effect_promotion(self) -> bool:
        return False

    def _tier(self, tier: str) -> dict[str, Any]:
        value = self.tiers.get(tier)
        if value is None:
            raise ValidationError("SOURCE_FRESHNESS_TIER_INVALID", "freshness tier is not present in the policy")
        return value

    def _snapshot(self, case_id: str, snapshot_id: str) -> RecordEnvelope:
        snapshot = self.repository.get_record(case_id, snapshot_id)
        if snapshot.record_type is not RecordType.SOURCE_SNAPSHOT:
            raise ValidationError("SOURCE_SNAPSHOT_INVALID", "snapshot_id is not a source snapshot")
        if not isinstance(snapshot.payload.get("source_id"), str) or not isinstance(snapshot.payload.get("content_sha256"), str):
            raise ValidationError("SOURCE_SNAPSHOT_INCOMPLETE", "source snapshot lacks identity or immutable content hash")
        _source_host(snapshot)
        _snapshot_identity(snapshot)
        return snapshot

    @staticmethod
    def _valid_document_key(document_key: str) -> str:
        if not _DOCUMENT_KEY.fullmatch(document_key):
            raise ValidationError("SOURCE_DOCUMENT_KEY_INVALID", "document key must be a stable bounded identifier, not source text")
        return document_key

    def _observed_time(self, snapshot: RecordEnvelope, supplied: str | None = None) -> datetime:
        raw = snapshot.payload.get("retrieved_at")
        if not isinstance(raw, str):
            raise ValidationError("SOURCE_FRESHNESS_TIME_INVALID", "source snapshot retrieved_at is invalid")
        retrieved = _parse_iso(raw)
        trusted_now = _parse_iso(now_iso())
        if retrieved > trusted_now + timedelta(seconds=self.max_future_clock_skew_seconds):
            raise ValidationError("SOURCE_FRESHNESS_TIME_UNTRUSTED", "snapshot retrieval time exceeds the future-skew limit")
        if supplied is not None:
            proposed = _parse_iso(supplied)
            if proposed != retrieved:
                raise ValidationError(
                    "SOURCE_FRESHNESS_TIME_UNTRUSTED",
                    "caller-supplied observation time cannot replace the retrieval-bound timestamp",
                )
        return retrieved

    def _next_due(self, observed: datetime, tier: str) -> str:
        hours = int(self._tier(tier)["max_snapshot_age_hours"])
        return (observed + timedelta(hours=hours)).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def _freshness_state(self, snapshot: RecordEnvelope, tier: str, observed: datetime, now: datetime | None = None) -> str:
        if not _complete_rendition(snapshot):
            return _INCOMPLETE
        if not _live_qualified(snapshot):
            return _PENDING
        current_time = now or _parse_iso(now_iso())
        if current_time > _parse_iso(self._next_due(observed, tier)):
            return _DUE
        return _CURRENT

    @staticmethod
    def _record_state(freshness_state: str) -> RecordState:
        if freshness_state == _CURRENT:
            return RecordState.CURRENT
        if freshness_state == _INCOMPLETE:
            return RecordState.BLOCKED
        if freshness_state == _CHANGE:
            return RecordState.STALE
        return RecordState.PENDING

    def _watch_payload(
        self,
        snapshot: RecordEnvelope,
        document_key: str,
        tier: str,
        observed: datetime,
        freshness_state: str,
    ) -> dict[str, Any]:
        identity, identity_hash = _snapshot_identity(snapshot)
        watch_identity_hash = sha_json(
            {
                "source_id": identity["source_id"],
                "document_identity_sha256": identity_hash,
                "tier": tier,
            }
        )
        return {
            "protocol_version": 1,
            "source_id": snapshot.payload["source_id"],
            "document_key": document_key,
            "canonical_locator": identity["canonical_locator"],
            "document_identity": identity,
            "document_identity_sha256": identity_hash,
            "watch_identity_sha256": watch_identity_hash,
            "lifecycle_state": "ACTIVE",
            "baseline_snapshot_id": snapshot.record_id,
            "last_observed_snapshot_id": snapshot.record_id,
            "observed_snapshot_ids": [snapshot.record_id],
            "active_content_sha256": snapshot.payload["content_sha256"],
            "source_role": "SYNTHETIC_TEST_ONLY" if snapshot.payload.get("synthetic_fixture") is True else "OFFICIAL_PRIMARY_SOURCE",
            "tier": tier,
            "freshness_state": freshness_state,
            "last_checked_at": observed.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "next_check_due_at": self._next_due(observed, tier),
            "as_of": observed.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "freshness_sla": self._next_due(observed, tier),
            "check_before_consequential_current_law_use": self._tier(tier)["check_before_consequential_current_law_use"],
            "runtime_network_fetch_enabled": False,
            "automatic_legal_effect_promotion": False,
            "automatic_conclusion_rewrite": False,
            "change_review_required": False,
            "dependent_binding_count": 0,
        }

    def _eligible_descendants(self, case_id: str, snapshot_id: str) -> list[str]:
        descendants = self.repository.descendant_ids(case_id, snapshot_id, limit=self.max_bound_dependents)
        eligible: list[str] = []
        for descendant_id in descendants:
            record = self.repository.get_record(case_id, descendant_id)
            if record.record_type in {RecordType.SOURCE_WATCH, RecordType.SOURCE_CHANGE}:
                continue
            eligible.append(descendant_id)
        return sorted(set(eligible))

    def register_watch(
        self,
        case_id: str,
        snapshot_id: str,
        document_key: str,
        tier: str = "P0",
        *,
        observed_at: str | None = None,
    ) -> dict[str, Any]:
        snapshot = self._snapshot(case_id, snapshot_id)
        key = self._valid_document_key(document_key)
        identity, _identity_hash = _snapshot_identity(snapshot)
        if key != identity["stable_document_key"]:
            raise ValidationError(
                "SOURCE_DOCUMENT_KEY_MISMATCH",
                "watch document key must equal the snapshot's validated stable document key",
            )
        self._tier(tier)
        observed = self._observed_time(snapshot, observed_at)
        freshness_state = self._freshness_state(snapshot, tier, observed)
        bindings = self._eligible_descendants(case_id, snapshot.record_id)
        watch, created, invalidated = self.repository.create_source_watch_atomic(
            case_id,
            snapshot.record_id,
            self._watch_payload(snapshot, key, tier, observed, freshness_state),
            {"source": "source-freshness-register", "network_fetch_performed": False},
            status=freshness_state,
            state=self._record_state(freshness_state),
            dependent_ids=bindings,
        )
        return {
            "watch": watch.model_dump(mode="json"),
            "bound_dependent_record_ids": bindings,
            "invalidated_record_ids": invalidated,
            "idempotent_reuse": not created,
            "runtime_network_fetch_enabled": False,
            "automatic_legal_effect_promotion": False,
        }

    def _validate_candidate(self, case_id: str, watch: RecordEnvelope, candidate_snapshot_id: str, document_key: str) -> tuple[RecordEnvelope, RecordEnvelope]:
        if watch.record_type is not RecordType.SOURCE_WATCH:
            raise ValidationError("SOURCE_WATCH_INVALID", "watch_id is not a source-freshness watch")
        if self._valid_document_key(document_key) != watch.payload.get("document_key"):
            raise ValidationError("SOURCE_DOCUMENT_KEY_MISMATCH", "candidate document key does not match the registered watch")
        baseline_id = watch.payload.get("baseline_snapshot_id")
        if not isinstance(baseline_id, str):
            raise ValidationError("SOURCE_WATCH_INVALID", "watch lacks a baseline snapshot")
        baseline = self._snapshot(case_id, baseline_id)
        candidate = self._snapshot(case_id, candidate_snapshot_id)
        if candidate.payload.get("source_id") != watch.payload.get("source_id"):
            raise ValidationError("SOURCE_ADAPTER_MISMATCH", "candidate snapshot belongs to another source adapter")
        if _source_host(candidate) != _source_host(baseline):
            raise ValidationError("SOURCE_ADAPTER_HOST_MISMATCH", "candidate snapshot host differs from the watched source host")
        baseline_identity, baseline_identity_hash = _snapshot_identity(baseline)
        candidate_identity, candidate_identity_hash = _snapshot_identity(candidate)
        if (
            baseline_identity != candidate_identity
            or baseline_identity_hash != candidate_identity_hash
            or candidate_identity_hash != watch.payload.get("document_identity_sha256")
            or candidate_identity["stable_document_key"] != watch.payload.get("document_key")
            or candidate_identity["canonical_locator"] != watch.payload.get("canonical_locator")
        ):
            raise ValidationError(
                "SOURCE_DOCUMENT_IDENTITY_MISMATCH",
                "candidate snapshot is not the exact registered document identity; explicit Human-approved rekeying is required",
            )
        return baseline, candidate

    def observe_snapshot(
        self,
        case_id: str,
        watch_id: str,
        candidate_snapshot_id: str,
        document_key: str,
        *,
        observed_at: str | None = None,
    ) -> dict[str, Any]:
        watch = self.repository.get_record(case_id, watch_id)
        baseline, candidate = self._validate_candidate(case_id, watch, candidate_snapshot_id, document_key)
        observed = self._observed_time(candidate, observed_at)
        prior_checked = watch.payload.get("last_checked_at")
        if not isinstance(prior_checked, str) or observed < _parse_iso(prior_checked):
            raise ValidationError(
                "SOURCE_FRESHNESS_TIME_ROLLBACK",
                "candidate retrieval time predates the watch's last trusted observation",
            )
        observed_snapshot_ids = watch.payload.get("observed_snapshot_ids")
        if not isinstance(observed_snapshot_ids, list) or not all(isinstance(item, str) for item in observed_snapshot_ids):
            raise ValidationError("SOURCE_WATCH_INVALID", "watch has no valid observed snapshot lineage")
        if candidate.record_id not in observed_snapshot_ids:
            observed_snapshot_ids = [*observed_snapshot_ids, candidate.record_id]
        if len(observed_snapshot_ids) > self.max_observed_snapshots:
            raise ValidationError(
                "SOURCE_OBSERVATION_HISTORY_LIMIT",
                "source observation history reached its bound; a reviewed watch rollover is required",
            )
        bindings = self._eligible_descendants(case_id, baseline.record_id)
        unchanged = baseline.payload.get("content_sha256") == candidate.payload.get("content_sha256")
        payload = dict(watch.payload)
        payload.update(
            {
                "last_observed_snapshot_id": candidate.record_id,
                "observed_snapshot_ids": observed_snapshot_ids,
                "last_checked_at": observed.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "next_check_due_at": self._next_due(observed, str(watch.payload.get("tier"))),
                "as_of": observed.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "freshness_sla": self._next_due(observed, str(watch.payload.get("tier"))),
            }
        )
        provenance = {"source": "source-freshness-observation", "network_fetch_performed": False}
        if unchanged:
            freshness_state = self._freshness_state(candidate, str(payload["tier"]), observed)
            payload["freshness_state"] = freshness_state
            payload["active_content_sha256"] = candidate.payload["content_sha256"]
            payload["change_review_required"] = False
            next_state = self._record_state(freshness_state)
            change_payload = {
                "watch_id": watch_id,
                "old_snapshot_id": baseline.record_id,
                "new_snapshot_id": candidate.record_id,
                "change_type": "NO_CONTENT_CHANGE",
                "content_hash_changed": False,
                "legal_effect": "NOT_INFERRED",
                "automatic_promotion": False,
                "observed_at": payload["last_checked_at"],
            }
            updated, change, invalidated = self.repository.apply_source_observation_atomic(
                case_id,
                watch_id,
                watch.version,
                candidate.record_id,
                bindings,
                payload,
                watch_status=freshness_state,
                watch_state=next_state,
                invalidate_dependents=next_state is not RecordState.CURRENT,
                change_payload=change_payload,
                change_status="NO_CONTENT_CHANGE",
                change_state=RecordState.CURRENT if freshness_state == _CURRENT else RecordState.PENDING,
                provenance=provenance,
            )
            return {
                "watch": updated.model_dump(mode="json"),
                "source_change": change.model_dump(mode="json"),
                "change_detected": False,
                "invalidated_record_ids": invalidated,
                "automatic_legal_effect_promotion": False,
            }

        candidate_complete = _complete_rendition(candidate)
        payload.update(
            {
                "freshness_state": _CHANGE,
                "change_review_required": True,
                "pending_candidate_snapshot_id": candidate.record_id,
                "pending_candidate_content_sha256": candidate.payload.get("content_sha256"),
            }
        )
        change_status = "CHANGE_DETECTED_REVIEW_REQUIRED" if candidate_complete else _INCOMPLETE
        change_payload = {
            "watch_id": watch_id,
            "old_snapshot_id": baseline.record_id,
            "new_snapshot_id": candidate.record_id,
            "change_type": "CONTENT_HASH_CHANGED",
            "content_hash_changed": True,
            "old_content_sha256": baseline.payload.get("content_sha256"),
            "new_content_sha256": candidate.payload.get("content_sha256"),
            "candidate_rendition_complete": candidate_complete,
            "legal_effect": "PENDING_HUMAN_AND_CITATOR_REVIEW" if candidate_complete else "BLOCKED_INCOMPLETE_RENDERING",
            "automatic_promotion": False,
            "automatic_conclusion_rewrite": False,
            "observed_at": payload["last_checked_at"],
        }
        updated, change, invalidated = self.repository.apply_source_observation_atomic(
            case_id,
            watch_id,
            watch.version,
            candidate.record_id,
            bindings,
            payload,
            watch_status=_CHANGE,
            watch_state=RecordState.STALE,
            invalidate_dependents=True,
            change_payload=change_payload,
            change_status=change_status,
            change_state=RecordState.PENDING if candidate_complete else RecordState.BLOCKED,
            provenance=provenance,
        )
        return {
            "watch": updated.model_dump(mode="json"),
            "source_change": change.model_dump(mode="json"),
            "change_detected": True,
            "invalidated_record_ids": invalidated,
            "automatic_legal_effect_promotion": False,
        }

    def reconcile_expired(self, case_id: str) -> list[str]:
        trusted_now = now_iso()
        now = _parse_iso(trusted_now)
        watches = self.repository.list_records(
            case_id,
            RecordType.SOURCE_WATCH,
            limit=_MAX_WATCHES_PER_CASE + 1,
        )
        if len(watches) > _MAX_WATCHES_PER_CASE:
            raise ValidationError("SOURCE_WATCH_LIMIT", "source watch expiration scan exceeded its safety bound")
        due_watches: list[tuple[str, int, str]] = []
        for watch in watches:
            due = watch.payload.get("next_check_due_at")
            if (
                watch.state is RecordState.CURRENT
                and watch.status == _CURRENT
                and isinstance(due, str)
                and _parse_iso(due) < now
            ):
                due_watches.append((watch.record_id, watch.version, due))
        if not due_watches:
            return []
        result = self.repository.expire_source_watches_atomic(case_id, due_watches, trusted_now)
        return result["invalidated_record_ids"]

    def status(self, case_id: str, *, observed_at: str | None = None) -> dict[str, Any]:
        self.reconcile_expired(case_id)
        now = _parse_iso(observed_at or now_iso())
        watches = self.repository.list_records(
            case_id,
            RecordType.SOURCE_WATCH,
            limit=_MAX_WATCHES_PER_CASE + 1,
        )
        if len(watches) > _MAX_WATCHES_PER_CASE:
            raise ValidationError("SOURCE_WATCH_LIMIT", "source watch status scan exceeded its safety bound")
        rows: list[dict[str, Any]] = []
        for watch in watches:
            payload = dict(watch.payload)
            projected = str(payload.get("freshness_state", watch.status))
            due = payload.get("next_check_due_at")
            if (
                watch.state is RecordState.CURRENT
                and watch.status == _CURRENT
                and isinstance(due, str)
                and _parse_iso(due) < now
            ):
                projected = _DUE
            rows.append(
                {
                    "watch_id": watch.record_id,
                    "source_id": payload.get("source_id"),
                    "document_key": payload.get("document_key"),
                    "stored_status": watch.status,
                    "projected_status": projected,
                    "state": watch.state.value,
                    "last_checked_at": payload.get("last_checked_at"),
                    "next_check_due_at": due,
                    "as_of": payload.get("as_of"),
                    "active_snapshot_id": payload.get("last_observed_snapshot_id"),
                    "active_content_sha256": payload.get("active_content_sha256"),
                    "source_role": payload.get("source_role"),
                    "freshness_sla": payload.get("freshness_sla"),
                    "blocker": None if projected == _CURRENT and watch.state is RecordState.CURRENT else projected,
                    "may_support_current_law": projected == _CURRENT and watch.state is RecordState.CURRENT,
                    "automatic_legal_effect_promotion": False,
                }
            )
        return {
            "watches": rows,
            "count": len(rows),
            "runtime_network_fetch_enabled": False,
            "automatic_legal_effect_promotion": False,
            "currentness_scope": "fresh source bytes only; Citator, temporal, authority, and Human gates remain separate",
        }
