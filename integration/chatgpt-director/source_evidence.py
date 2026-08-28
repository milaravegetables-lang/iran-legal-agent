from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any


class SourceEvidenceError(RuntimeError):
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


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


class SourceEvidence:
    PROTOCOL = "raw-byte-source-evidence/1"

    def __init__(self, project_sources_root: Path, legal_core_root: Path):
        self.project_sources_root = project_sources_root.resolve()
        self.legal_core_root = legal_core_root.resolve()

    def _exact_join(self, root: Path, parts: tuple[str, ...]):
        current = root
        for part in parts:
            if not current.is_dir():
                return None
            match = next((entry for entry in current.iterdir() if entry.name == part), None)
            if match is None:
                return None
            current = match
        return current

    def resolve(self, reference: str) -> dict[str, Any]:
        if not isinstance(reference, str) or not reference.strip():
            raise SourceEvidenceError("SOURCE_REFERENCE_REQUIRED")
        reference = reference.strip()
        if "\\" in reference:
            raise SourceEvidenceError("SOURCE_REFERENCE_CANONICAL_REQUIRED")
        if reference.startswith("references/"):
            pure = PurePosixPath(reference)
            parts = pure.parts
            if (
                pure.as_posix() != reference
                or not parts
                or parts[0] != "references"
                or any(part in {"", ".", ".."} for part in parts)
            ):
                raise SourceEvidenceError("SOURCE_REFERENCE_CANONICAL_REQUIRED")
            candidate = self._exact_join(self.legal_core_root, tuple(parts))
            source_class = "LEGAL_CORE_REFERENCE"
            allowed_root = self.legal_core_root
        else:
            if (
                "/" in reference
                or reference in {".", ".."}
                or Path(reference).is_absolute()
            ):
                raise SourceEvidenceError("SOURCE_REFERENCE_CANONICAL_REQUIRED")
            candidate = self._exact_join(self.project_sources_root, (reference,))
            source_class = "PROJECT_SOURCE"
            allowed_root = self.project_sources_root
        if candidate is None:
            raise SourceEvidenceError("SOURCE_REFERENCE_UNRESOLVED_OR_UNAUTHORIZED")
        resolved = candidate.resolve()
        if not _inside(resolved, allowed_root) or not resolved.is_file():
            raise SourceEvidenceError("SOURCE_REFERENCE_UNRESOLVED_OR_UNAUTHORIZED")
        return {
            "reference": reference,
            "path": str(resolved),
            "source_class": source_class,
            "supports_verified_current": False,
        }

    def _snapshot_material(
        self, reference: str
    ) -> tuple[dict[str, Any], bytes, str, str]:
        resolved = self.resolve(reference)
        data = Path(resolved["path"]).read_bytes()
        source_sha = _sha(data)
        snapshot_id = _sha(
            _canon(
                [
                    self.PROTOCOL,
                    "snapshot",
                    resolved["reference"],
                    resolved["source_class"],
                    source_sha,
                    len(data),
                ]
            )
        )
        return resolved, data, source_sha, snapshot_id

    def snapshot(
        self, reference: str, include_text: bool = True
    ) -> dict[str, Any]:
        if not isinstance(include_text, bool):
            raise SourceEvidenceError(
                "SOURCE_INCLUDE_TEXT_BOOL_REQUIRED"
            )
        resolved, data, source_sha, snapshot_id = (
            self._snapshot_material(reference)
        )
        try:
            text = data.decode("utf-8", errors="strict")
            if "\x00" in text:
                text = None
                utf8_status = "UNSUPPORTED_BINARY_TEXT"
            else:
                utf8_status = "VALID_UTF8"
        except UnicodeDecodeError:
            text = None
            utf8_status = "INVALID_UTF8"
        out = {
            "protocol": self.PROTOCOL,
            "reference": resolved["reference"],
            "source_class": resolved["source_class"],
            "supports_verified_current": False,
            "source_sha256": source_sha,
            "source_snapshot_id": snapshot_id,
            "byte_length": len(data),
            "utf8_status": utf8_status,
            "text_complete": text is not None,
        }
        if include_text and text is not None:
            out["text"] = text
            out["text_sha256"] = _sha(text.encode("utf-8"))
        return out

    def _span_token(
        self,
        resolved: dict[str, Any],
        data: bytes,
        source_sha: str,
        snapshot_id: str,
        start: int,
        end: int,
    ) -> dict[str, Any]:
        if start < 0 or end <= start or end > len(data):
            raise SourceEvidenceError("SOURCE_SPAN_RANGE_INVALID")
        raw = data[start:end]
        try:
            decoded = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise SourceEvidenceError(
                "SOURCE_SPAN_NOT_UTF8_BOUNDARY"
            ) from exc
        span_sha = _sha(raw)
        span_id = _sha(
            _canon(
                [
                    self.PROTOCOL,
                    "span",
                    snapshot_id,
                    resolved["reference"],
                    resolved["source_class"],
                    start,
                    end,
                    span_sha,
                ]
            )
        )
        return {
            "protocol": self.PROTOCOL,
            "reference": resolved["reference"],
            "source_class": resolved["source_class"],
            "supports_verified_current": False,
            "source_sha256": source_sha,
            "source_snapshot_id": snapshot_id,
            "span_id": span_id,
            "byte_start": start,
            "byte_end": end,
            "span_sha256": span_sha,
            "decoded_text": decoded,
            "decoded_text_sha256": _sha(
                decoded.encode("utf-8")
            ),
        }

    def find(
        self, reference: str, needle: str
    ) -> dict[str, Any]:
        if not isinstance(needle, str) or not needle:
            raise SourceEvidenceError(
                "SOURCE_NEEDLE_NONEMPTY_STRING_REQUIRED"
            )
        resolved, data, source_sha, snapshot_id = (
            self._snapshot_material(reference)
        )
        try:
            decoded_source = data.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise SourceEvidenceError(
                "SOURCE_TEXT_NOT_VALID_UTF8"
            ) from exc
        if "\x00" in decoded_source:
            raise SourceEvidenceError("SOURCE_TEXT_UNSUPPORTED_BINARY")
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
            self._span_token(
                resolved,
                data,
                source_sha,
                snapshot_id,
                start,
                start + len(needle_bytes),
            )
            for start in starts
        ]
        return {
            "protocol": self.PROTOCOL,
            "reference": resolved["reference"],
            "source_class": resolved["source_class"],
            "supports_verified_current": False,
            "source_sha256": source_sha,
            "source_snapshot_id": snapshot_id,
            "needle_sha256": _sha(needle_bytes),
            "occurrence_count": len(spans),
            "ambiguous": len(spans) > 1,
            "spans": spans,
        }

    def verify(self, token: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(token, dict):
            raise SourceEvidenceError(
                "SOURCE_SPAN_TOKEN_OBJECT_REQUIRED"
            )
        reference = token.get("reference")
        if not isinstance(reference, str) or not reference:
            raise SourceEvidenceError(
                "SOURCE_SPAN_REFERENCE_INVALID"
            )
        resolved, data, source_sha, snapshot_id = (
            self._snapshot_material(reference)
        )
        if token.get("protocol") != self.PROTOCOL:
            raise SourceEvidenceError(
                "SOURCE_SPAN_PROTOCOL_MISMATCH"
            )
        if token.get("source_class") != resolved["source_class"]:
            raise SourceEvidenceError(
                "SOURCE_SPAN_CLASS_MISMATCH"
            )
        if token.get("supports_verified_current") is not False:
            raise SourceEvidenceError(
                "SOURCE_SPAN_CURRENTNESS_CAPABILITY_FORGED"
            )
        if (
            token.get("source_sha256") != source_sha
            or token.get("source_snapshot_id") != snapshot_id
        ):
            raise SourceEvidenceError(
                "SOURCE_SPAN_SNAPSHOT_STALE_OR_REPLAYED"
            )
        start = token.get("byte_start")
        end = token.get("byte_end")
        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or not isinstance(end, int)
            or isinstance(end, bool)
        ):
            raise SourceEvidenceError(
                "SOURCE_SPAN_RANGE_TYPE_INVALID"
            )
        expected = self._span_token(
            resolved,
            data,
            source_sha,
            snapshot_id,
            start,
            end,
        )
        for field in (
            "span_id",
            "span_sha256",
            "decoded_text",
            "decoded_text_sha256",
        ):
            if token.get(field) != expected[field]:
                raise SourceEvidenceError(
                    f"SOURCE_SPAN_TOKEN_MISMATCH:{field}"
                )
        return {"valid": True, "span": expected}
