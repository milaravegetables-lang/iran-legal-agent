"""Strict immutable identity for one official-source document and exact span."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any
from urllib.parse import SplitResult, urlsplit, urlunsplit

from .errors import ValidationError


DOCUMENT_IDENTITY_SCHEMA_VERSION = 1
_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{2,127}$")
_REQUIRED = {
    "schema_version",
    "source_id",
    "canonical_locator",
    "stable_document_key",
    "publication_key",
    "issue_key",
    "span_key",
}


def canonical_source_locator(raw: str) -> str:
    if not isinstance(raw, str) or len(raw) > 4_096 or raw != raw.strip():
        raise ValidationError("SOURCE_DOCUMENT_IDENTITY_INVALID", "canonical source locator is invalid")
    try:
        parsed = urlsplit(raw)
        port = parsed.port
    except ValueError as exc:
        raise ValidationError("SOURCE_DOCUMENT_IDENTITY_INVALID", "canonical source locator is malformed") from exc
    host = (parsed.hostname or "").encode("idna").decode("ascii").lower()
    if (
        parsed.scheme.lower() != "https"
        or not host
        or parsed.username
        or parsed.password
        or parsed.fragment
        or port not in {None, 443}
    ):
        raise ValidationError(
            "SOURCE_DOCUMENT_IDENTITY_INVALID",
            "document identity requires a credential-free HTTPS locator without a fragment",
        )
    path = parsed.path or "/"
    if any(part in {".", ".."} for part in path.split("/")):
        raise ValidationError("SOURCE_DOCUMENT_IDENTITY_INVALID", "document locator contains dot segments")
    normalized = SplitResult("https", host, path, parsed.query, "")
    return urlunsplit(normalized)


def _identity_key(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _KEY.fullmatch(value):
        raise ValidationError(
            "SOURCE_DOCUMENT_IDENTITY_INVALID",
            f"document identity field {field} must be a stable bounded identifier",
        )
    return value


def normalize_document_identity(
    value: dict[str, Any],
    *,
    expected_source_id: str | None = None,
    expected_locator: str | None = None,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != _REQUIRED:
        raise ValidationError(
            "SOURCE_DOCUMENT_IDENTITY_INVALID",
            "document identity must contain exactly the version, source, locator, document, publication, issue, and span fields",
        )
    if value.get("schema_version") != DOCUMENT_IDENTITY_SCHEMA_VERSION:
        raise ValidationError("SOURCE_DOCUMENT_IDENTITY_INVALID", "document identity schema version is unsupported")
    source_id = _identity_key(value.get("source_id"), "source_id")
    locator = canonical_source_locator(value.get("canonical_locator"))
    if expected_source_id is not None and source_id != expected_source_id:
        raise ValidationError("SOURCE_DOCUMENT_IDENTITY_INVALID", "document identity source does not match the snapshot adapter")
    if expected_locator is not None and locator != canonical_source_locator(expected_locator):
        raise ValidationError("SOURCE_DOCUMENT_IDENTITY_INVALID", "document identity locator does not match the retrieved locator")
    return {
        "schema_version": DOCUMENT_IDENTITY_SCHEMA_VERSION,
        "source_id": source_id,
        "canonical_locator": locator,
        "stable_document_key": _identity_key(value.get("stable_document_key"), "stable_document_key"),
        "publication_key": _identity_key(value.get("publication_key"), "publication_key"),
        "issue_key": _identity_key(value.get("issue_key"), "issue_key"),
        "span_key": _identity_key(value.get("span_key"), "span_key"),
    }


def derive_document_identity(source_id: str, locator: str) -> dict[str, Any]:
    canonical = canonical_source_locator(locator)
    digest = hashlib.sha256(f"{source_id}\n{canonical}".encode("utf-8")).hexdigest()[:24].upper()
    stable_key = f"DOC-{digest}"
    return normalize_document_identity(
        {
            "schema_version": DOCUMENT_IDENTITY_SCHEMA_VERSION,
            "source_id": source_id,
            "canonical_locator": canonical,
            "stable_document_key": stable_key,
            "publication_key": source_id,
            "issue_key": stable_key,
            "span_key": "FULL-DOCUMENT",
        },
        expected_source_id=source_id,
        expected_locator=canonical,
    )


def document_identity_sha256(value: dict[str, Any]) -> str:
    normalized = normalize_document_identity(value)
    encoded = json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

