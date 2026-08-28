"""Bounded immutable document ingestion; all extracted content remains untrusted data."""
from __future__ import annotations

import base64
import binascii
import hashlib
import os
import re
import uuid
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from .config import RuntimeConfig
from .errors import ValidationError
from .guardrails import GuardrailEngine
from .models import DocumentUpload, RecordType
from .repository import CaseRepository


class DocumentIngestor:
    ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".txt", ".md", ".csv", ".xlsx", ".wav", ".mp3"}

    def __init__(self, config: RuntimeConfig, repository: CaseRepository, guardrails: GuardrailEngine) -> None:
        self.config = config
        self.repository = repository
        self.guardrails = guardrails

    def _decode(self, upload: DocumentUpload) -> bytes:
        try:
            data = base64.b64decode(upload.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValidationError("DOCUMENT_BASE64_INVALID", "document content is not valid base64") from exc
        if not data:
            raise ValidationError("DOCUMENT_EMPTY", "empty documents are not accepted")
        if len(data) > self.config.max_document_bytes:
            raise ValidationError("DOCUMENT_TOO_LARGE", "document exceeds the configured byte ceiling")
        return data

    def _inspect_xlsx(self, data_path: Path) -> dict[str, Any]:
        total = 0
        sheets = 0
        try:
            with zipfile.ZipFile(data_path) as archive:
                if archive.testzip() is not None:
                    raise ValidationError("DOCUMENT_ARCHIVE_CORRUPT", "spreadsheet archive failed CRC validation")
                for info in archive.infolist():
                    path = PurePosixPath(info.filename)
                    if path.is_absolute() or "\\" in info.filename or any(part in {"", ".", ".."} for part in path.parts):
                        raise ValidationError("DOCUMENT_ARCHIVE_UNSAFE", "spreadsheet contains an unsafe member path")
                    total += info.file_size
                    if total > self.config.max_archive_uncompressed_bytes:
                        raise ValidationError("DOCUMENT_ARCHIVE_TOO_LARGE", "spreadsheet expansion exceeds the configured ceiling")
                    if info.compress_size and info.file_size / info.compress_size > 200:
                        raise ValidationError("DOCUMENT_ARCHIVE_RATIO", "spreadsheet contains a suspicious compression ratio")
                    if info.filename.startswith("xl/worksheets/sheet") and info.filename.endswith(".xml"):
                        sheets += 1
        except zipfile.BadZipFile as exc:
            raise ValidationError("DOCUMENT_ARCHIVE_CORRUPT", "spreadsheet is not a valid XLSX archive") from exc
        return {"sheet_count": sheets, "uncompressed_bytes": total}

    def _metadata(self, filename: str, data: bytes, stored_path: Path) -> tuple[dict[str, Any], str | None]:
        suffix = Path(filename).suffix.lower()
        metadata: dict[str, Any] = {
            "extension": suffix,
            "bytes": len(data),
            "extraction_status": "PENDING",
            "rendition_complete": False,
        }
        extracted: str | None = None
        if suffix in {".txt", ".md", ".csv"}:
            try:
                extracted = data.decode("utf-8")
                metadata["extraction_status"] = "COMPLETE"
                metadata["rendition_complete"] = True
                metadata["text_characters"] = len(extracted)
            except UnicodeDecodeError:
                metadata["extraction_status"] = "INCOMPLETE_ENCODING"
        elif suffix == ".pdf":
            metadata["page_count_hint"] = len(re.findall(rb"/Type\s*/Page\b", data)) or None
            metadata["extraction_status"] = "PENDING_PDF_RENDERER"
        elif suffix == ".xlsx":
            metadata.update(self._inspect_xlsx(stored_path))
            metadata["extraction_status"] = "PENDING_SPREADSHEET_RENDERER"
        elif suffix in {".png", ".jpg", ".jpeg"}:
            metadata["extraction_status"] = "PENDING_OCR"
        elif suffix in {".wav", ".mp3"}:
            metadata["extraction_status"] = "PENDING_TRANSCRIPTION"
        if extracted is not None:
            metadata["untrusted_content_scan"] = self.guardrails.scan_untrusted_content(extracted)
        else:
            metadata["untrusted_content_scan"] = {
                "prompt_injection_suspected": False,
                "matched_rule_ids": [],
                "instruction_treatment": "DATA_ONLY",
                "scan_status": "NO_TEXT_AVAILABLE",
            }
        return metadata, extracted

    def ingest(self, case_id: str, upload: DocumentUpload) -> dict[str, Any]:
        self.repository.get_case(case_id)
        suffix = Path(upload.filename).suffix.lower()
        if suffix not in self.ALLOWED_EXTENSIONS:
            raise ValidationError("DOCUMENT_TYPE_UNSUPPORTED", "document extension is not allowed")
        data = self._decode(upload)
        digest = hashlib.sha256(data).hexdigest()
        directory = self.config.data_root / "cases" / case_id / "documents" / digest
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        destination = directory / upload.filename
        if destination.exists():
            if destination.is_symlink() or not destination.is_file() or hashlib.sha256(destination.read_bytes()).hexdigest() != digest:
                raise ValidationError("DOCUMENT_STORAGE_CONFLICT", "existing content-addressed document does not match")
        else:
            temporary = directory / f".{uuid.uuid4().hex}.tmp"
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, destination)
            finally:
                if temporary.exists():
                    temporary.unlink()
        metadata, extracted = self._metadata(upload.filename, data, destination)
        document_id = "document_" + uuid.uuid4().hex
        version_id = "document_version_" + uuid.uuid4().hex
        relative_path = destination.relative_to(self.config.data_root).as_posix()
        definitions = [
            {
                "record_id": document_id,
                "record_type": RecordType.DOCUMENT,
                "payload": {
                    "filename": upload.filename,
                    "content_sha256": digest,
                    "storage_reference": relative_path,
                    "metadata": metadata,
                },
                "provenance": upload.provenance,
                "status": "REGISTERED",
                "dependencies": [],
            },
            {
                "record_id": version_id,
                "record_type": RecordType.DOCUMENT_VERSION,
                "payload": {
                    "document_id": document_id,
                    "filename": upload.filename,
                    "content_sha256": digest,
                    "storage_reference": relative_path,
                    "metadata": metadata,
                    "extracted_text_sha256": hashlib.sha256(extracted.encode("utf-8")).hexdigest() if extracted is not None else None,
                    "extracted_text": extracted if extracted is not None and len(extracted) <= 20000 else None,
                    "content_is_untrusted_data": True,
                },
                "provenance": upload.provenance,
                "status": metadata["extraction_status"],
                "dependencies": [(document_id, "DOCUMENT->VERSION")],
            },
        ]
        records = self.repository.create_record_batch(case_id, definitions)
        return {
            "document": records[0].model_dump(mode="json"),
            "document_version": records[1].model_dump(mode="json"),
            "content_sha256": digest,
            "rendition_complete": metadata["rendition_complete"],
            "warnings": [] if metadata["rendition_complete"] else ["Rendition/extraction is incomplete and must not support definitive claims."],
        }

    def ingest_version(self, case_id: str, document_id: str, upload: DocumentUpload) -> dict[str, Any]:
        document = self.repository.get_record(case_id, document_id)
        if document.record_type is not RecordType.DOCUMENT:
            raise ValidationError("DOCUMENT_ID_INVALID", "document_id does not identify a document")
        suffix = Path(upload.filename).suffix.lower()
        if suffix not in self.ALLOWED_EXTENSIONS:
            raise ValidationError("DOCUMENT_TYPE_UNSUPPORTED", "document extension is not allowed")
        data = self._decode(upload)
        digest = hashlib.sha256(data).hexdigest()
        directory = self.config.data_root / "cases" / case_id / "documents" / digest
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        destination = directory / upload.filename
        if destination.exists():
            if destination.is_symlink() or not destination.is_file() or hashlib.sha256(destination.read_bytes()).hexdigest() != digest:
                raise ValidationError("DOCUMENT_STORAGE_CONFLICT", "existing content-addressed document does not match")
        else:
            temporary = directory / f".{uuid.uuid4().hex}.tmp"
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(descriptor, "wb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, destination)
            finally:
                if temporary.exists():
                    temporary.unlink()
        metadata, extracted = self._metadata(upload.filename, data, destination)
        previous_versions = [
            record
            for record in self.repository.list_records(case_id, RecordType.DOCUMENT_VERSION)
            if record.payload.get("document_id") == document_id
        ]
        version = self.repository.create_record(
            case_id,
            RecordType.DOCUMENT_VERSION,
            {
                "document_id": document_id,
                "filename": upload.filename,
                "content_sha256": digest,
                "storage_reference": destination.relative_to(self.config.data_root).as_posix(),
                "metadata": metadata,
                "extracted_text_sha256": hashlib.sha256(extracted.encode("utf-8")).hexdigest() if extracted is not None else None,
                "extracted_text": extracted if extracted is not None and len(extracted) <= 20000 else None,
                "content_is_untrusted_data": True,
            },
            upload.provenance,
            status=metadata["extraction_status"],
            dependencies=[(document_id, "DOCUMENT->VERSION")],
        )
        invalidated: list[str] = []
        for prior in previous_versions:
            invalidated.extend(
                self.repository.invalidate_descendants(case_id, prior.record_id, f"new document version {version.record_id} registered")
            )
        return {
            "document_id": document_id,
            "document_version": version.model_dump(mode="json"),
            "content_sha256": digest,
            "invalidated_record_ids": sorted(set(invalidated)),
            "rendition_complete": metadata["rendition_complete"],
            "warnings": [] if metadata["rendition_complete"] else ["Rendition/extraction is incomplete and must not support definitive claims."],
        }
