"""Out-of-band, source-specific acceptance artifacts for optional live adapters."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .core_adapter import LEGAL_CORE_HASH


QUALIFICATION_CONTRACT = "PINNED-QUALIFICATION-v1"
_ARTIFACT_ID = re.compile(r"^AQ-[A-Z0-9][A-Z0-9-]{2,63}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_CAPABILITY_FIELDS = {
    "public_access",
    "document_retrieval",
    "search_semantics",
    "historical_behavior",
    "rendition_completeness",
    "negative_inference_controls",
    "adversarial_tests",
    "terms_and_robots_review",
    "rate_limit_review",
    "redirect_identity_tests",
}


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class QualificationDecision:
    verified: bool
    reason: str
    artifact_id: str | None = None
    artifact_sha256: str | None = None


class AdapterQualificationVerifier:
    def __init__(
        self,
        root: Path | None,
        references: tuple[tuple[str, str, str], ...],
        adapters: dict[str, dict[str, Any]],
    ) -> None:
        self.root = root.resolve() if root is not None else None
        self.references = {source_id: (artifact_id, digest) for source_id, artifact_id, digest in references}
        self.adapters = adapters

    def verify(self, source_id: str) -> QualificationDecision:
        reference = self.references.get(source_id)
        if reference is None:
            return QualificationDecision(False, "PENDING_NO_PINNED_ACCEPTANCE_ARTIFACT")
        artifact_id, expected_sha = reference
        if not _ARTIFACT_ID.fullmatch(artifact_id) or not _SHA256.fullmatch(expected_sha):
            return QualificationDecision(False, "PENDING_INVALID_ACCEPTANCE_REFERENCE", artifact_id)
        if self.root is None:
            return QualificationDecision(False, "PENDING_ACCEPTANCE_ROOT_UNAVAILABLE", artifact_id)
        path = (self.root / f"{artifact_id}.json").resolve()
        try:
            path.relative_to(self.root)
        except ValueError:
            return QualificationDecision(False, "PENDING_UNSAFE_ACCEPTANCE_PATH", artifact_id)
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 64 * 1024:
            return QualificationDecision(False, "PENDING_ACCEPTANCE_ARTIFACT_UNAVAILABLE", artifact_id)
        try:
            raw = path.read_bytes()
            actual_sha = hashlib.sha256(raw).hexdigest()
            value = json.loads(raw.decode("utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return QualificationDecision(False, "PENDING_ACCEPTANCE_ARTIFACT_INVALID", artifact_id)
        if actual_sha != expected_sha:
            return QualificationDecision(False, "PENDING_ACCEPTANCE_HASH_MISMATCH", artifact_id, actual_sha)
        if not isinstance(value, dict) or set(value) != {
            "schema_version",
            "contract_id",
            "artifact_id",
            "source_id",
            "qualification_status",
            "qualified_at",
            "expires_at",
            "legal_core_hash",
            "official_host",
            "integrity_method",
            "capabilities",
            "independent_review",
        }:
            return QualificationDecision(False, "PENDING_ACCEPTANCE_SCHEMA_INVALID", artifact_id, actual_sha)
        adapter = self.adapters.get(source_id, {})
        official_url = adapter.get("official_url")
        official_host = (urlsplit(official_url).hostname or "").lower() if isinstance(official_url, str) else ""
        qualified_at = _parse_time(value.get("qualified_at"))
        expires_at = _parse_time(value.get("expires_at"))
        now = datetime.now(UTC)
        capabilities = value.get("capabilities")
        review = value.get("independent_review")
        valid_review = bool(
            isinstance(review, dict)
            and set(review) == {"status", "reviewer_provenance", "independence_boundary", "evidence_sha256"}
            and review.get("status") == "PASS"
            and isinstance(review.get("reviewer_provenance"), str)
            and len(review["reviewer_provenance"]) >= 12
            and isinstance(review.get("independence_boundary"), str)
            and len(review["independence_boundary"]) >= 12
            and isinstance(review.get("evidence_sha256"), str)
            and _SHA256.fullmatch(review["evidence_sha256"])
        )
        valid_capabilities = bool(
            isinstance(capabilities, dict)
            and set(capabilities) == _CAPABILITY_FIELDS
            and all(value is True for value in capabilities.values())
        )
        valid = bool(
            value.get("schema_version") == 1
            and value.get("contract_id") == QUALIFICATION_CONTRACT
            and value.get("artifact_id") == artifact_id
            and value.get("source_id") == source_id
            and value.get("qualification_status") == "APPROVED"
            and value.get("legal_core_hash") == LEGAL_CORE_HASH
            and value.get("official_host") == official_host
            and value.get("integrity_method") == "SHA256_OUT_OF_BAND_PIN"
            and qualified_at is not None
            and expires_at is not None
            and qualified_at <= now < expires_at
            and expires_at - qualified_at <= timedelta(days=366)
            and valid_capabilities
            and valid_review
        )
        if not valid:
            return QualificationDecision(False, "PENDING_ACCEPTANCE_REQUIREMENTS_UNMET", artifact_id, actual_sha)
        return QualificationDecision(True, "VERIFIED_BY_PINNED_ACCEPTANCE_ARTIFACT", artifact_id, actual_sha)
