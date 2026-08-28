from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


class SourceHandleError(RuntimeError):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canon(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _under(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


class SourceHandleEvidence:
    PROTOCOL = "source-handle-evidence/1"

    def __init__(self, project_sources_root: Path, legal_core_root: Path):
        self.project_sources_root = project_sources_root.resolve()
        self.legal_core_root = legal_core_root.resolve()

    def _classify(self, path: str) -> tuple[Path, str, str]:
        if not isinstance(path, str) or not path:
            raise SourceHandleError("SOURCE_HANDLE_TRUSTED_PATH_REQUIRED")
        resolved = Path(path).resolve()
        if _under(resolved, self.project_sources_root):
            rel = resolved.relative_to(self.project_sources_root).as_posix()
            source_class = "PROJECT_SOURCE"
        elif _under(resolved, self.legal_core_root):
            rel = resolved.relative_to(self.legal_core_root).as_posix()
            source_class = "LEGAL_CORE_REFERENCE"
        else:
            raise SourceHandleError("SOURCE_HANDLE_UNTRUSTED_PATH")
        if not resolved.is_file():
            raise SourceHandleError("SOURCE_HANDLE_PATH_NOT_FILE")
        return resolved, source_class, rel

    def _context(self, coverage_ids: list[str], workflow_ids: list[str]) -> dict[str, Any]:
        if not isinstance(coverage_ids, list) or not all(isinstance(x, str) and x for x in coverage_ids):
            raise SourceHandleError("SOURCE_HANDLE_COVERAGE_IDS_INVALID")
        if not isinstance(workflow_ids, list) or not all(isinstance(x, str) and x for x in workflow_ids):
            raise SourceHandleError("SOURCE_HANDLE_WORKFLOW_IDS_INVALID")
        if len(set(coverage_ids)) != len(coverage_ids):
            raise SourceHandleError("SOURCE_HANDLE_COVERAGE_IDS_DUPLICATE")
        if len(set(workflow_ids)) != len(workflow_ids):
            raise SourceHandleError("SOURCE_HANDLE_WORKFLOW_IDS_DUPLICATE")
        return {
            "coverage_ids": sorted(coverage_ids),
            "workflow_ids": sorted(workflow_ids),
        }

    def _trusted_source(self, record: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(record, dict):
            raise SourceHandleError("SOURCE_HANDLE_PACKET_RECORD_INVALID")
        if record.get("exists") is not True:
            return None
        resolved, source_class, canonical_rel = self._classify(record.get("path"))
        data = resolved.read_bytes()
        source_sha = _sha(data)
        declared_sha = record.get("sha256")
        if declared_sha != source_sha:
            raise SourceHandleError("SOURCE_HANDLE_PACKET_SHA_MISMATCH")
        return {
            "reference": record.get("reference"),
            "source_class": source_class,
            "canonical_source_path": canonical_rel,
            "absolute_path": str(resolved),
            "source_sha256": source_sha,
            "byte_length": len(data),
            "supports_verified_current": False,
        }

    def catalog(
        self,
        coverage_ids: list[str],
        workflow_ids: list[str],
        source_records: list[dict[str, Any]],
    ) -> dict[str, Any]:
        context = self._context(coverage_ids, workflow_ids)
        if not isinstance(source_records, list):
            raise SourceHandleError("SOURCE_HANDLE_PACKET_LIST_INVALID")
        trusted: list[dict[str, Any]] = []
        unresolved: list[str] = []
        for record in source_records:
            item = self._trusted_source(record)
            if item is None:
                ref = record.get("reference") if isinstance(record, dict) else None
                if isinstance(ref, str) and ref:
                    unresolved.append(ref)
                continue
            trusted.append(item)
        trusted.sort(key=lambda x: (x["source_class"], x["canonical_source_path"], x["source_sha256"]))
        base_ids = [
            [x["source_class"], x["canonical_source_path"], x["source_sha256"], x["byte_length"]]
            for x in trusted
        ]
        catalog_id = _sha(_canon([self.PROTOCOL, "catalog", context, base_ids]))
        handles: list[dict[str, Any]] = []
        for item in trusted:
            handle_id = _sha(
                _canon([
                    self.PROTOCOL,
                    "handle",
                    catalog_id,
                    item["source_class"],
                    item["canonical_source_path"],
                    item["source_sha256"],
                    item["byte_length"],
                ])
            )
            public = {k: v for k, v in item.items() if k != "absolute_path"}
            public["source_handle_id"] = handle_id
            public["catalog_id"] = catalog_id
            handles.append(public)
        return {
            "protocol": self.PROTOCOL,
            "catalog_id": catalog_id,
            "context": context,
            "handles": handles,
            "unresolved_references": sorted(set(unresolved)),
        }

    def _materialize(
        self,
        catalog: dict[str, Any],
        source_records: list[dict[str, Any]],
        source_handle_id: str,
    ) -> tuple[dict[str, Any], bytes]:
        if not isinstance(source_handle_id, str) or not source_handle_id:
            raise SourceHandleError("SOURCE_HANDLE_ID_REQUIRED")
        target = next(
            (x for x in catalog.get("handles", []) if x.get("source_handle_id") == source_handle_id),
            None,
        )
        if not isinstance(target, dict):
            raise SourceHandleError("SOURCE_HANDLE_UNKNOWN_OR_STALE")
        for record in source_records:
            if not isinstance(record, dict) or record.get("exists") is not True:
                continue
            resolved, source_class, canonical_rel = self._classify(record.get("path"))
            if source_class != target["source_class"] or canonical_rel != target["canonical_source_path"]:
                continue
            data = resolved.read_bytes()
            digest = _sha(data)
            if record.get("sha256") != digest:
                raise SourceHandleError("SOURCE_HANDLE_PACKET_SHA_MISMATCH")
            if digest != target["source_sha256"] or len(data) != target["byte_length"]:
                raise SourceHandleError("SOURCE_HANDLE_STALE_OR_REPLAYED")
            return target, data
        raise SourceHandleError("SOURCE_HANDLE_UNKNOWN_OR_STALE")

    def _prepare(
        self,
        coverage_ids: list[str],
        workflow_ids: list[str],
        source_records: list[dict[str, Any]],
        source_handle_id: str,
    ) -> tuple[dict[str, Any], dict[str, Any], bytes]:
        catalog = self.catalog(coverage_ids, workflow_ids, source_records)
        target, data = self._materialize(catalog, source_records, source_handle_id)
        return catalog, target, data

    def _decode(self, data: bytes) -> tuple[str | None, str]:
        try:
            text = data.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            return None, "INVALID_UTF8"
        if "\x00" in text:
            return None, "UNSUPPORTED_BINARY_TEXT"
        return text, "VALID_UTF8"

    def snapshot(
        self,
        coverage_ids: list[str],
        workflow_ids: list[str],
        source_records: list[dict[str, Any]],
        source_handle_id: str,
        include_text: bool = True,
    ) -> dict[str, Any]:
        if not isinstance(include_text, bool):
            raise SourceHandleError("SOURCE_HANDLE_INCLUDE_TEXT_BOOL_REQUIRED")
        catalog, target, data = self._prepare(
            coverage_ids, workflow_ids, source_records, source_handle_id
        )
        text, utf8_status = self._decode(data)
        out = dict(target)
        out.update({
            "protocol": self.PROTOCOL,
            "catalog_id": catalog["catalog_id"],
            "utf8_status": utf8_status,
            "text_complete": text is not None,
        })
        if include_text and text is not None:
            out["text"] = text
            out["text_sha256"] = _sha(text.encode("utf-8"))
        return out

    def _span_token(
        self,
        target: dict[str, Any],
        catalog_id: str,
        data: bytes,
        start: int,
        end: int,
    ) -> dict[str, Any]:
        if not isinstance(start, int) or isinstance(start, bool):
            raise SourceHandleError("SOURCE_HANDLE_SPAN_RANGE_TYPE_INVALID")
        if not isinstance(end, int) or isinstance(end, bool):
            raise SourceHandleError("SOURCE_HANDLE_SPAN_RANGE_TYPE_INVALID")
        if start < 0 or end <= start or end > len(data):
            raise SourceHandleError("SOURCE_HANDLE_SPAN_RANGE_INVALID")
        raw = data[start:end]
        try:
            decoded = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise SourceHandleError("SOURCE_HANDLE_SPAN_NOT_UTF8_BOUNDARY") from exc
        span_sha = _sha(raw)
        span_id = _sha(_canon([
            self.PROTOCOL,
            "span",
            catalog_id,
            target["source_handle_id"],
            target["source_sha256"],
            start,
            end,
            span_sha,
        ]))
        return {
            "protocol": self.PROTOCOL,
            "catalog_id": catalog_id,
            "source_handle_id": target["source_handle_id"],
            "source_class": target["source_class"],
            "canonical_source_path": target["canonical_source_path"],
            "supports_verified_current": False,
            "source_sha256": target["source_sha256"],
            "byte_start": start,
            "byte_end": end,
            "span_sha256": span_sha,
            "span_id": span_id,
            "decoded_text": decoded,
            "decoded_text_sha256": _sha(decoded.encode("utf-8")),
        }

    def find(
        self,
        coverage_ids: list[str],
        workflow_ids: list[str],
        source_records: list[dict[str, Any]],
        source_handle_id: str,
        needle: str,
    ) -> dict[str, Any]:
        if not isinstance(needle, str) or not needle:
            raise SourceHandleError("SOURCE_HANDLE_NEEDLE_REQUIRED")
        catalog, target, data = self._prepare(
            coverage_ids, workflow_ids, source_records, source_handle_id
        )
        text, status = self._decode(data)
        if text is None:
            raise SourceHandleError(f"SOURCE_HANDLE_TEXT_UNAVAILABLE:{status}")
        needle_bytes = needle.encode("utf-8")
        starts: list[int] = []
        cursor = 0
        while True:
            index = data.find(needle_bytes, cursor)
            if index < 0:
                break
            starts.append(index)
            cursor = index + 1
        spans = [
            self._span_token(target, catalog["catalog_id"], data, start, start + len(needle_bytes))
            for start in starts
        ]
        return {
            "protocol": self.PROTOCOL,
            "catalog_id": catalog["catalog_id"],
            "source_handle_id": target["source_handle_id"],
            "source_class": target["source_class"],
            "canonical_source_path": target["canonical_source_path"],
            "source_sha256": target["source_sha256"],
            "needle_sha256": _sha(needle_bytes),
            "occurrence_count": len(spans),
            "ambiguous": len(spans) > 1,
            "spans": spans,
        }

    def verify(
        self,
        coverage_ids: list[str],
        workflow_ids: list[str],
        source_records: list[dict[str, Any]],
        token: dict[str, Any],
    ) -> dict[str, Any]:
        if not isinstance(token, dict):
            raise SourceHandleError("SOURCE_HANDLE_SPAN_TOKEN_OBJECT_REQUIRED")
        source_handle_id = token.get("source_handle_id")
        catalog, target, data = self._prepare(
            coverage_ids, workflow_ids, source_records, source_handle_id
        )
        if token.get("protocol") != self.PROTOCOL:
            raise SourceHandleError("SOURCE_HANDLE_SPAN_PROTOCOL_MISMATCH")
        if token.get("catalog_id") != catalog["catalog_id"]:
            raise SourceHandleError("SOURCE_HANDLE_CROSS_PACKET_REPLAY")
        for field in (
            "source_class",
            "canonical_source_path",
            "source_sha256",
        ):
            if token.get(field) != target[field]:
                raise SourceHandleError(f"SOURCE_HANDLE_SPAN_SOURCE_MISMATCH:{field}")
        if token.get("supports_verified_current") is not False:
            raise SourceHandleError("SOURCE_HANDLE_CURRENTNESS_CAPABILITY_FORGED")
        start = token.get("byte_start")
        end = token.get("byte_end")
        expected = self._span_token(
            target, catalog["catalog_id"], data, start, end
        )
        for field in (
            "span_id",
            "span_sha256",
            "decoded_text",
            "decoded_text_sha256",
        ):
            if token.get(field) != expected[field]:
                raise SourceHandleError(f"SOURCE_HANDLE_SPAN_TOKEN_MISMATCH:{field}")
        return {"valid": True, "span": expected}
