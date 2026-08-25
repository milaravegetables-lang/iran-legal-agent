"""Verified official-source adapter boundary and immutable snapshot storage."""
from __future__ import annotations

import hashlib
import ipaddress
import os
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .adapter_qualification import AdapterQualificationVerifier
from .config import RuntimeConfig
from .core_adapter import LegalCoreAdapter
from .core_contracts import source_snapshot_contract
from .document_identity import derive_document_identity, document_identity_sha256, normalize_document_identity
from .errors import SourceUnavailableError, ValidationError
from .guardrails import GuardrailEngine
from .models import RecordState, RecordType
from .repository import CaseRepository, now_iso
from .version import RUNTIME_VERSION


@dataclass(frozen=True, slots=True)
class SourceAdapterStatus:
    source_id: str
    official_identity: str
    public_access: str
    search_method: str
    document_retrieval: str
    historical_access: str
    runtime_access: str
    qualification_status: str
    qualification_artifact_id: str
    qualification_artifact_sha256: str

    def as_dict(self) -> dict[str, str]:
        return {
            "source_id": self.source_id,
            "official_identity": self.official_identity,
            "public_access": self.public_access,
            "search_method": self.search_method,
            "document_retrieval": self.document_retrieval,
            "historical_access": self.historical_access,
            "runtime_access": self.runtime_access,
            "qualification_status": self.qualification_status,
            "qualification_artifact_id": self.qualification_artifact_id,
            "qualification_artifact_sha256": self.qualification_artifact_sha256,
        }


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_hosts: set[str], maximum: int = 3) -> None:
        super().__init__()
        self.allowed_hosts = allowed_hosts
        self.maximum = maximum
        self.count = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        self.count += 1
        parsed = urllib.parse.urlparse(newurl)
        if self.count > self.maximum or parsed.scheme != "https" or parsed.hostname not in self.allowed_hosts:
            raise urllib.error.HTTPError(newurl, code, "unsafe redirect denied", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class OfficialSourceEngine:
    def __init__(
        self,
        config: RuntimeConfig,
        repository: CaseRepository,
        core: LegalCoreAdapter,
        guardrails: GuardrailEngine,
    ) -> None:
        self.config = config
        self.repository = repository
        self.core = core
        self.guardrails = guardrails
        self._adapters = {item["adapter_id"]: item for item in core.list_source_adapters()}
        self._qualification = AdapterQualificationVerifier(
            config.adapter_qualification_root,
            config.adapter_qualification_references,
            self._adapters,
        )

    def adapter_status(self, source_id: str) -> SourceAdapterStatus:
        adapter = self._adapters.get(source_id)
        if adapter is None:
            raise ValidationError("SOURCE_ADAPTER_UNKNOWN", "source family is not present in the protected registry")
        identity = "VERIFIED" if adapter.get("research_evidence_status") == "VERIFIED-OFFICIAL" else "PENDING"
        qualification = self._qualification.verify(source_id)
        capability = "VERIFIED_BY_PINNED_QUALIFICATION" if qualification.verified else "PENDING"
        runtime = "VERIFIED" if qualification.verified else "PENDING"
        return SourceAdapterStatus(
            source_id,
            identity,
            capability,
            capability,
            capability,
            capability,
            runtime,
            qualification.reason,
            qualification.artifact_id or "NONE",
            qualification.artifact_sha256 or "NONE",
        )

    def list_statuses(self) -> list[dict[str, str]]:
        return [self.adapter_status(source_id).as_dict() for source_id in sorted(self._adapters)]

    def _registered_adapter_hosts(self, source_id: str) -> frozenset[str]:
        """Return only the exact HTTPS host identity recorded for this adapter.

        A global operator allowlist limits where the process may connect.  It
        must not let a caller relabel one official institution's document as
        another adapter's source merely because both hosts are on that list.
        """
        adapter = self._adapters.get(source_id)
        if adapter is None:
            raise ValidationError("SOURCE_ADAPTER_UNKNOWN", "source family is not present in the protected registry")
        official_url = adapter.get("official_url")
        parsed = urllib.parse.urlparse(official_url) if isinstance(official_url, str) else None
        host = (parsed.hostname or "").lower() if parsed else ""
        if (
            parsed is None
            or parsed.scheme != "https"
            or not host
            or parsed.username
            or parsed.password
        ):
            raise ValidationError(
                "SOURCE_ADAPTER_HOST_UNVERIFIED",
                "the selected source adapter has no registered HTTPS host identity",
            )
        return frozenset({host})

    def _validate_network_target(self, source_id: str, url: str) -> tuple[str, frozenset[str]]:
        adapter_hosts = self._registered_adapter_hosts(source_id)
        parsed = urllib.parse.urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not host or parsed.username or parsed.password:
            raise ValidationError("SOURCE_URL_INVALID", "only credential-free HTTPS source URLs are allowed")
        if host not in adapter_hosts:
            raise ValidationError(
                "SOURCE_ADAPTER_HOST_MISMATCH",
                "source URL host does not match the registered host for the selected source adapter",
            )
        try:
            addresses = {item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
        except socket.gaierror as exc:
            raise SourceUnavailableError("OFFICIAL_SOURCE_UNAVAILABLE", "source host could not be resolved", retryable=True) from exc
        for address in addresses:
            ip = ipaddress.ip_address(address)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
                raise ValidationError("SOURCE_SSRF_DENIED", "source host resolves to a prohibited network address")
        status = self.adapter_status(source_id)
        if status.runtime_access != "VERIFIED":
            raise SourceUnavailableError("OFFICIAL_SOURCE_UNAVAILABLE", "runtime access requires an exact pinned acceptance artifact")
        if host not in set(self.config.official_hosts):
            raise ValidationError("SOURCE_HOST_DENIED", "source host is not in the configured verified allowlist")
        return host, adapter_hosts

    def retrieve(self, case_id: str, source_id: str, url: str) -> dict[str, Any]:
        self.repository.get_case(case_id)
        host, adapter_hosts = self._validate_network_target(source_id, url)
        redirect = SafeRedirectHandler(set(adapter_hosts))
        opener = urllib.request.build_opener(redirect, urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        request = urllib.request.Request(url, headers={"User-Agent": f"iran-legal-agent-runtime/{RUNTIME_VERSION}"})
        try:
            with opener.open(request, timeout=self.config.source_timeout_seconds) as response:
                data = response.read(self.config.max_source_response_bytes + 1)
                final_url = response.geturl()
                content_type = response.headers.get("Content-Type", "application/octet-stream")
                response_metadata = {
                    "initial_url": url,
                    "final_url": final_url,
                    "transport": "HTTPS",
                    "status_code": int(getattr(response, "status", 200) or 200),
                    "response_headers": {
                        "etag": response.headers.get("ETag"),
                        "last_modified": response.headers.get("Last-Modified"),
                        "date": response.headers.get("Date"),
                    },
                }
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise SourceUnavailableError("OFFICIAL_SOURCE_UNAVAILABLE", "official source retrieval failed; no absence inference is permitted", retryable=True) from exc
        if len(data) > self.config.max_source_response_bytes:
            raise ValidationError("SOURCE_RESPONSE_TOO_LARGE", "source response exceeds the configured ceiling")
        final_host = (urllib.parse.urlparse(final_url).hostname or "").lower()
        if final_host not in adapter_hosts:
            raise ValidationError("SOURCE_REDIRECT_DENIED", "source redirected outside the selected adapter host identity")
        return self.store_snapshot(
            case_id,
            source_id,
            final_url,
            data,
            content_type,
            synthetic_fixture=False,
            retrieval_status="RETRIEVED_RUNTIME_VERIFIED_ADAPTER",
            retrieval_metadata=response_metadata,
        )

    @staticmethod
    def _rendition_manifest(content_type: str, data: bytes, supplied: dict[str, Any] | None) -> dict[str, Any]:
        """Normalize a rendition manifest conservatively.

        A non-empty text response is not proof that tables, annexes, images,
        footnotes, or later pages were actually rendered.  A caller must
        supply a complete manifest before the snapshot can support an
        affirmative current-law conclusion.
        """
        if supplied is None:
            return {
                "manifest_version": 1,
                "complete": False,
                "status": "INCOMPLETE",
                "content_type": content_type,
                "expected_units": None,
                "rendered_units": 0,
                "attachments_complete": False,
                "tables_complete": False,
                "annexes_complete": False,
                "footnotes_complete": False,
                "images_complete": False,
                "missing_material_regions": ["UNVERIFIED_RENDER_MANIFEST"],
                "ocr_gaps": [],
                "notes": "No complete rendition manifest was supplied.",
            }
        if not isinstance(supplied, dict):
            raise ValidationError("RENDITION_MANIFEST_INVALID", "rendition manifest must be an object")
        missing = supplied.get("missing_material_regions", [])
        ocr_gaps = supplied.get("ocr_gaps", [])
        if not isinstance(missing, list) or not all(isinstance(item, str) for item in missing):
            raise ValidationError("RENDITION_MANIFEST_INVALID", "missing_material_regions must be a string list")
        if not isinstance(ocr_gaps, list) or not all(isinstance(item, str) for item in ocr_gaps):
            raise ValidationError("RENDITION_MANIFEST_INVALID", "ocr_gaps must be a string list")
        expected = supplied.get("expected_units")
        rendered = supplied.get("rendered_units")
        if expected is not None and (not isinstance(expected, int) or expected < 0):
            raise ValidationError("RENDITION_MANIFEST_INVALID", "expected_units must be a non-negative integer or null")
        if rendered is not None and (not isinstance(rendered, int) or rendered < 0):
            raise ValidationError("RENDITION_MANIFEST_INVALID", "rendered_units must be a non-negative integer or null")
        complete_flags = {
            key: supplied.get(key) is True
            for key in ("attachments_complete", "tables_complete", "annexes_complete", "footnotes_complete", "images_complete")
        }
        complete = bool(
            supplied.get("complete") is True
            and bool(data)
            and expected is not None
            and rendered == expected
            and not missing
            and not ocr_gaps
            and all(complete_flags.values())
        )
        return {
            "manifest_version": 1,
            "complete": complete,
            "status": "COMPLETE" if complete else "INCOMPLETE",
            "content_type": content_type,
            "expected_units": expected,
            "rendered_units": rendered,
            **complete_flags,
            "missing_material_regions": missing,
            "ocr_gaps": ocr_gaps,
            "notes": str(supplied.get("notes", ""))[:2_000],
        }

    def store_snapshot(
        self,
        case_id: str,
        source_id: str,
        url: str,
        data: bytes,
        content_type: str,
        *,
        synthetic_fixture: bool,
        retrieval_status: str,
        retrieval_metadata: dict[str, Any] | None = None,
        rendition_manifest: dict[str, Any] | None = None,
        document_identity: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.repository.get_case(case_id)
        if source_id not in self._adapters and not synthetic_fixture:
            raise ValidationError("SOURCE_ADAPTER_UNKNOWN", "source family is not present in the protected registry")
        manifest = self._rendition_manifest(content_type, data, rendition_manifest)
        if retrieval_metadata is not None and not isinstance(retrieval_metadata, dict):
            raise ValidationError("SOURCE_RETRIEVAL_METADATA_INVALID", "retrieval metadata must be an object")
        if document_identity is not None and not isinstance(document_identity, dict):
            raise ValidationError("SOURCE_DOCUMENT_IDENTITY_INVALID", "document identity must be an object")
        metadata = retrieval_metadata or {
            "initial_url": url,
            "final_url": url,
            "transport": "SYNTHETIC" if synthetic_fixture else "UNVERIFIED",
            "status_code": None,
            "response_headers": {},
        }
        identity = (
            normalize_document_identity(
                document_identity,
                expected_source_id=source_id,
                expected_locator=url,
            )
            if document_identity is not None
            else derive_document_identity(source_id, url)
        )
        identity_sha256 = document_identity_sha256(identity)
        digest = hashlib.sha256(data).hexdigest()
        target = self.config.data_root / "snapshots" / digest
        if target.exists():
            if target.is_symlink() or target.read_bytes() != data:
                raise ValidationError("SOURCE_SNAPSHOT_CONFLICT", "existing source snapshot bytes do not match")
        else:
            temporary = self.config.data_root / "tmp" / f"snapshot-{uuid.uuid4().hex}.tmp"
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
                if target.exists():
                    if target.is_symlink() or target.read_bytes() != data:
                        raise ValidationError("SOURCE_SNAPSHOT_CONFLICT", "concurrent source snapshot bytes do not match")
                else:
                    os.replace(temporary, target)
            finally:
                if temporary.exists():
                    temporary.unlink()
        decoded = data.decode("utf-8", errors="replace") if content_type.startswith("text/") else ""
        scan = self.guardrails.scan_untrusted_content(decoded) if decoded else {"prompt_injection_suspected": False, "matched_rule_ids": [], "instruction_treatment": "DATA_ONLY", "scan_status": "NO_TEXT_AVAILABLE"}
        status = self.adapter_status(source_id).as_dict() if source_id in self._adapters else {
            "source_id": source_id,
            "official_identity": "NOT_APPLICABLE_SYNTHETIC_FIXTURE",
            "public_access": "NOT_APPLICABLE_SYNTHETIC_FIXTURE",
            "search_method": "NOT_APPLICABLE_SYNTHETIC_FIXTURE",
            "document_retrieval": "NOT_APPLICABLE_SYNTHETIC_FIXTURE",
            "historical_access": "NOT_APPLICABLE_SYNTHETIC_FIXTURE",
            "runtime_access": "NOT_APPLICABLE_SYNTHETIC_FIXTURE",
            "qualification_status": "NOT_APPLICABLE_SYNTHETIC_FIXTURE",
            "qualification_artifact_id": "NONE",
            "qualification_artifact_sha256": "NONE",
        }
        if not synthetic_fixture and retrieval_status == "RETRIEVED_RUNTIME_VERIFIED_ADAPTER":
            # These two capabilities are established by this successful, bounded
            # retrieval.  Search and historical access remain Pending unless a
            # separately tested adapter proves them.
            status["public_access"] = "VERIFIED_BY_SUCCESSFUL_RETRIEVAL"
            status["document_retrieval"] = "VERIFIED_BY_SUCCESSFUL_RETRIEVAL"
        record_id = "source_snapshot_" + uuid.uuid4().hex
        payload = {
            "source_id": source_id,
            "source_url": url,
            "retrieved_at": now_iso(),
            "content_sha256": digest,
            "content_type": content_type,
            "bytes": len(data),
            "storage_reference": target.relative_to(self.config.data_root).as_posix(),
            "retrieval_status": retrieval_status,
            "retrieval_metadata": metadata,
            "document_identity": identity,
            "document_identity_sha256": identity_sha256,
            "adapter_verification": status,
            "synthetic_fixture": synthetic_fixture,
            "rendition_manifest": manifest,
            "rendition_complete": manifest["complete"],
            "untrusted_content_scan": scan,
        }
        payload["core_contract"] = self.core.validate_contract(
            "source-snapshot",
            source_snapshot_contract(case_id, record_id, payload),
        )
        record = self.repository.create_record(
            case_id,
            RecordType.SOURCE_SNAPSHOT,
            payload,
            {"source": "official-source-adapter" if not synthetic_fixture else "synthetic-test-fixture"},
            status=retrieval_status,
            state=RecordState.CURRENT if not synthetic_fixture else RecordState.PENDING,
            record_id=record_id,
        )
        return record.model_dump(mode="json")

    def store_fixture_snapshot(self, case_id: str, text: str, *, rendition_complete: bool = False) -> dict[str, Any]:
        manifest = None
        if rendition_complete:
            manifest = {
                "complete": True,
                "expected_units": 1,
                "rendered_units": 1,
                "attachments_complete": True,
                "tables_complete": True,
                "annexes_complete": True,
                "footnotes_complete": True,
                "images_complete": True,
                "missing_material_regions": [],
                "ocr_gaps": [],
                "notes": "Synthetic test-only complete rendition manifest.",
            }
        return self.store_snapshot(
            case_id,
            "SYNTHETIC-FIXTURE",
            "https://fixture.invalid/not-an-official-source",
            text.encode("utf-8"),
            "text/plain; charset=utf-8",
            synthetic_fixture=True,
            retrieval_status="SYNTHETIC_TEST_ONLY",
            rendition_manifest=manifest,
            document_identity={
                "schema_version": 1,
                "source_id": "SYNTHETIC-FIXTURE",
                "canonical_locator": "https://fixture.invalid/not-an-official-source",
                "stable_document_key": "LAW-42",
                "publication_key": "SYNTHETIC-FIXTURE",
                "issue_key": "LAW-42",
                "span_key": "FULL-DOCUMENT",
            },
        )
