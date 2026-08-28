"""Case, document, timeline, question, and evidence tool handlers."""
from __future__ import annotations

import difflib
from collections import Counter, defaultdict
from typing import Any

from ..errors import ScopeDeniedError, ValidationError
from ..ingestion import DocumentIngestor
from ..models import CaseCreateRequest, DocumentUpload, RecordState, RecordType
from ..repository import CaseRepository


def _dump(value: Any) -> dict[str, Any]:
    return value.model_dump(mode="json")


class CaseDocumentHandlers:
    TOOL_IDS = {
        "create_case", "get_case", "update_case_metadata", "list_case_items", "create_matter", "link_entity", "get_case_state",
        "register_document", "register_document_version", "get_document", "extract_document_metadata", "compare_document_versions",
        "build_rendition_manifest", "mark_incomplete_rendering", "add_event", "build_timeline", "detect_timeline_conflicts",
        "compile_legal_questions", "get_question", "update_question_status", "register_evidence", "build_fact_matrix",
        "build_evidence_matrix", "build_contradiction_matrix", "check_cross_case_provenance",
    }

    def __init__(self, repository: CaseRepository, ingestor: DocumentIngestor) -> None:
        self.repository = repository
        self.ingestor = ingestor

    def handle(self, tool_id: str, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        method = getattr(self, f"tool_{tool_id}", None)
        if method is None:
            raise ValidationError("TOOL_HANDLER_MISSING", f"no case/document handler for {tool_id}")
        return method(case_id, args, actor_class, run_id)

    def tool_create_case(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        request = CaseCreateRequest(**args)
        case = self.repository.create_case(request)
        return {"case": _dump(case), "requested_scope_placeholder": case_id}

    def tool_get_case(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        return {"case": _dump(self.repository.get_case(case_id))}

    def tool_update_case_metadata(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        case = self.repository.update_case_metadata(
            case_id, args["metadata_patch"], args["provenance"], args["expected_version"]
        )
        return {"case": _dump(case)}

    def tool_list_case_items(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record_type = RecordType(args["record_type"]) if args["record_type"] else None
        records = self.repository.list_records(
            case_id,
            record_type,
            include_stale=args["include_stale"],
            current_only=args["current_only"],
            limit=args["limit"],
        )
        return {"items": [_dump(record) for record in records], "count": len(records)}

    def tool_create_matter(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.create_record(
            case_id,
            RecordType.MATTER,
            {"title": args["title"], "description": args["description"]},
            args["provenance"],
            status="OPEN",
        )
        return {"matter": _dump(record)}

    def tool_link_entity(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        entity_id = None
        role_id = None
        import uuid
        entity_id = "entity_" + uuid.uuid4().hex
        role_id = "role_at_event_" + uuid.uuid4().hex
        role_dependencies = [(entity_id, "ENTITY->ROLE")]
        if args["event_id"]:
            self.repository.get_record(case_id, args["event_id"])
            role_dependencies.append((args["event_id"], "EVENT->ROLE"))
        records = self.repository.create_record_batch(
            case_id,
            [
                {
                    "record_id": entity_id,
                    "record_type": RecordType.ENTITY,
                    "payload": {"display_name": args["display_name"], "attributes": args["attributes"], "identity_merge": "EXPLICIT_ONLY"},
                    "provenance": args["provenance"],
                    "status": "IDENTITY_UNMERGED",
                    "dependencies": [],
                },
                {
                    "record_id": role_id,
                    "record_type": RecordType.ROLE_AT_EVENT,
                    "payload": {"entity_id": entity_id, "role": args["role"], "event_id": args["event_id"]},
                    "provenance": args["provenance"],
                    "status": "RECORDED",
                    "dependencies": role_dependencies,
                },
            ],
        )
        return {"entity": _dump(records[0]), "role_at_event": _dump(records[1])}

    def tool_get_case_state(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        records = self.repository.list_records(case_id, limit=1000)
        type_counts = Counter(record.record_type.value for record in records)
        state_counts = Counter(record.state.value for record in records)
        blockers = [
            {"record_id": record.record_id, "record_type": record.record_type.value, "status": record.status}
            for record in records
            if record.state in {RecordState.BLOCKED, RecordState.STALE, RecordState.INVALID}
        ]
        return {"case": _dump(self.repository.get_case(case_id)), "record_type_counts": dict(type_counts), "state_counts": dict(state_counts), "blockers": blockers}

    def tool_register_document(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        return self.ingestor.ingest(case_id, DocumentUpload(**args))

    def tool_register_document_version(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        upload = DocumentUpload(
            filename=args["filename"],
            content_base64=args["content_base64"],
            provenance=args["provenance"],
            idempotency_key=None,
        )
        return self.ingestor.ingest_version(case_id, args["document_id"], upload)

    def tool_get_document(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.get_record(case_id, args["record_id"], args["version"])
        if record.record_type not in {RecordType.DOCUMENT, RecordType.DOCUMENT_VERSION}:
            raise ValidationError("DOCUMENT_ID_INVALID", "record is not a document or document version")
        return {"document": _dump(record)}

    def tool_extract_document_metadata(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.get_record(case_id, args["record_id"])
        if record.record_type not in {RecordType.DOCUMENT, RecordType.DOCUMENT_VERSION}:
            raise ValidationError("DOCUMENT_ID_INVALID", "record is not a document or document version")
        return {
            "record_id": record.record_id,
            "content_sha256": record.payload.get("content_sha256"),
            "metadata": record.payload.get("metadata", {}),
            "content_is_untrusted_data": True,
        }

    def tool_compare_document_versions(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        left = self.repository.get_record(case_id, args["left_version_id"])
        right = self.repository.get_record(case_id, args["right_version_id"])
        if left.record_type is not RecordType.DOCUMENT_VERSION or right.record_type is not RecordType.DOCUMENT_VERSION:
            raise ValidationError("DOCUMENT_VERSION_INVALID", "both inputs must be document versions")
        if left.payload.get("document_id") != right.payload.get("document_id"):
            raise ValidationError("DOCUMENT_VERSION_MISMATCH", "versions belong to different documents")
        left_text = left.payload.get("extracted_text") or ""
        right_text = right.payload.get("extracted_text") or ""
        diff = list(
            difflib.unified_diff(
                left_text.splitlines(), right_text.splitlines(), fromfile=left.record_id, tofile=right.record_id, lineterm="", n=2
            )
        )[:200]
        return {
            "same_content": left.payload.get("content_sha256") == right.payload.get("content_sha256"),
            "left_sha256": left.payload.get("content_sha256"),
            "right_sha256": right.payload.get("content_sha256"),
            "bounded_text_diff": diff,
            "diff_truncated": len(diff) == 200,
        }

    def tool_build_rendition_manifest(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.get_record(case_id, args["document_version_id"])
        if record.record_type is not RecordType.DOCUMENT_VERSION:
            raise ValidationError("DOCUMENT_VERSION_INVALID", "record is not a document version")
        count = args["page_or_sheet_count"]
        complete = count is not None and args["rendered_units"] == count and not args["missing_units"]
        payload = dict(record.payload)
        payload["rendition_manifest"] = {
            "page_or_sheet_count": count,
            "rendered_units": args["rendered_units"],
            "missing_units": args["missing_units"],
            "notes": args["notes"],
            "complete": complete,
        }
        payload.setdefault("metadata", {})["rendition_complete"] = complete
        updated = self.repository.update_record(
            case_id, record.record_id, payload, {"source": "rendition-manifest-tool"}, status="RENDITION_COMPLETE" if complete else "INCOMPLETE_RENDERING"
        )
        return {"document_version": _dump(updated), "rendition_complete": complete}

    def tool_mark_incomplete_rendering(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.get_record(case_id, args["document_version_id"])
        if record.record_type is not RecordType.DOCUMENT_VERSION:
            raise ValidationError("DOCUMENT_VERSION_INVALID", "record is not a document version")
        payload = dict(record.payload)
        payload.setdefault("metadata", {})["rendition_complete"] = False
        payload["incomplete_rendering_reason"] = args["reason"]
        updated = self.repository.update_record(
            case_id, record.record_id, payload, {"source": "rendition-control-tool"}, status="INCOMPLETE_RENDERING", state=RecordState.PENDING
        )
        return {"document_version": _dump(updated), "rendition_complete": False}

    def tool_add_event(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        dependencies = [(identifier, "SOURCE->EVENT") for identifier in args["source_record_ids"]]
        record = self.repository.create_record(
            case_id,
            RecordType.EVENT,
            {"event_date": args["event_date"], "event_type": args["event_type"], "description": args["description"], "source_record_ids": args["source_record_ids"]},
            args["provenance"],
            status="RECORDED",
            dependencies=dependencies,
        )
        return {"event": _dump(record)}

    def _timeline_conflicts(self, events: list[Any]) -> list[dict[str, Any]]:
        groups: dict[tuple[str, str], list[Any]] = defaultdict(list)
        for event in events:
            groups[(str(event.payload.get("event_date")), str(event.payload.get("event_type")))].append(event)
        conflicts = []
        for (event_date, event_type), items in groups.items():
            descriptions = {str(item.payload.get("description")) for item in items}
            if len(items) > 1 and len(descriptions) > 1:
                conflicts.append({"event_date": event_date, "event_type": event_type, "event_ids": [item.record_id for item in items], "resolution": "UNRESOLVED"})
        return conflicts

    def tool_build_timeline(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        events = self.repository.list_records(case_id, RecordType.EVENT, include_stale=False)
        ordered = sorted(events, key=lambda item: (str(item.payload.get("event_date", "")), item.record_id))
        conflicts = self._timeline_conflicts(ordered)
        record = self.repository.create_record(
            case_id,
            RecordType.TIMELINE,
            {"event_ids": [event.record_id for event in ordered], "conflicts": conflicts},
            {"source": "timeline-builder"},
            status="CONFLICTS_PRESENT" if conflicts else "CURRENT",
            state=RecordState.PENDING if conflicts else RecordState.CURRENT,
            dependencies=[(event.record_id, "EVENT->TIMELINE") for event in ordered],
        )
        return {"timeline": _dump(record), "events": [_dump(event) for event in ordered], "conflicts": conflicts}

    def tool_detect_timeline_conflicts(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        events = self.repository.list_records(case_id, RecordType.EVENT, include_stale=False)
        conflicts = self._timeline_conflicts(events)
        return {"conflicts": conflicts, "count": len(conflicts)}

    def tool_compile_legal_questions(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        if not 1 <= len(args["questions"]) <= 24:
            raise ValidationError("QUESTION_FANOUT_INVALID", "question fanout must be between 1 and 24")
        definitions = []
        for index, candidate in enumerate(args["questions"]):
            if not isinstance(candidate, dict) or not isinstance(candidate.get("text"), str) or not candidate["text"].strip():
                raise ValidationError("QUESTION_INPUT_INVALID", f"question candidate {index} is invalid")
            source_ids = candidate.get("source_record_ids", [])
            if not isinstance(source_ids, list) or not all(isinstance(item, str) for item in source_ids):
                raise ValidationError("QUESTION_INPUT_INVALID", f"question candidate {index} source IDs are invalid")
            definitions.append(
                {
                    "record_type": RecordType.LEGAL_QUESTION,
                    "payload": {"text": candidate["text"], "status": "OPEN", "origin": args["origin"], "source_record_ids": source_ids},
                    "provenance": {"source": args["origin"]},
                    "status": "OPEN",
                    "dependencies": [(identifier, "SOURCE->QUESTION") for identifier in source_ids],
                }
            )
        records = self.repository.create_record_batch(case_id, definitions)
        return {"questions": [_dump(record) for record in records], "count": len(records)}

    def tool_get_question(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.get_record(case_id, args["question_id"])
        if record.record_type is not RecordType.LEGAL_QUESTION:
            raise ValidationError("QUESTION_ID_INVALID", "record is not a legal question")
        return {"question": _dump(record)}

    def tool_update_question_status(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.get_record(case_id, args["question_id"])
        if record.record_type is not RecordType.LEGAL_QUESTION:
            raise ValidationError("QUESTION_ID_INVALID", "record is not a legal question")
        payload = dict(record.payload)
        payload.update({"status": args["status"], "status_reason": args["reason"]})
        state = RecordState.CURRENT if args["status"] in {"OPEN", "RESOLVED"} else RecordState.PENDING
        updated = self.repository.update_record(case_id, record.record_id, payload, {"source": "question-status-tool"}, status=args["status"], state=state)
        return {"question": _dump(updated)}

    def tool_register_evidence(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.create_record(
            case_id,
            RecordType.EVIDENCE,
            {"evidence_type": args["evidence_type"], "description": args["description"], "source_record_ids": args["source_record_ids"], "classification": "UNTRUSTED_EVIDENCE"},
            args["provenance"],
            status="REGISTERED",
            dependencies=[(identifier, "SOURCE->EVIDENCE") for identifier in args["source_record_ids"]],
        )
        return {"evidence": _dump(record)}

    def tool_build_fact_matrix(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        candidates = args["fact_candidates"]
        if not 1 <= len(candidates) <= 100:
            raise ValidationError("FACT_MATRIX_INVALID", "fact candidate count must be between 1 and 100")
        definitions = []
        for index, candidate in enumerate(candidates):
            if not isinstance(candidate, dict) or not isinstance(candidate.get("statement"), str) or not candidate["statement"].strip():
                raise ValidationError("FACT_INPUT_INVALID", f"fact candidate {index} is invalid")
            sources = candidate.get("source_record_ids", [])
            if not isinstance(sources, list) or not sources:
                raise ValidationError("FACT_PROVENANCE_REQUIRED", f"fact candidate {index} needs source_record_ids")
            definitions.append(
                {
                    "record_type": RecordType.FACT,
                    "payload": {
                        "statement": candidate["statement"],
                        "subject_key": candidate.get("subject_key"),
                        "value": candidate.get("value"),
                        "source_record_ids": sources,
                        "verification_status": candidate.get("verification_status", "ALLEGED"),
                    },
                    "provenance": {"source": "fact-matrix-input"},
                    "status": candidate.get("verification_status", "ALLEGED"),
                    "state": RecordState.PENDING,
                    "dependencies": [(identifier, "SOURCE->FACT") for identifier in sources],
                }
            )
        facts = self.repository.create_record_batch(case_id, definitions)
        matrix = self.repository.create_record(
            case_id,
            RecordType.EVIDENCE,
            {"matrix_type": "FACT_MATRIX", "fact_ids": [fact.record_id for fact in facts]},
            {"source": "fact-matrix-builder"},
            status="BUILT",
            dependencies=[(fact.record_id, "FACT->MATRIX") for fact in facts],
        )
        return {"facts": [_dump(fact) for fact in facts], "matrix": _dump(matrix)}

    def tool_build_evidence_matrix(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        facts = self.repository.list_records(case_id, RecordType.FACT, include_stale=False)
        evidence = [record for record in self.repository.list_records(case_id, RecordType.EVIDENCE, include_stale=False) if not record.payload.get("matrix_type")]
        rows = []
        for fact in facts:
            source_ids = set(fact.payload.get("source_record_ids", []))
            linked = [item.record_id for item in evidence if item.record_id in source_ids or source_ids.intersection(item.payload.get("source_record_ids", []))]
            rows.append({"fact_id": fact.record_id, "evidence_ids": linked, "gap": not linked})
        dependencies = [(record.record_id, "ITEM->EVIDENCE-MATRIX") for record in [*facts, *evidence]]
        matrix = self.repository.create_record(case_id, RecordType.EVIDENCE, {"matrix_type": "EVIDENCE_MATRIX", "rows": rows}, {"source": "evidence-matrix-builder"}, status="GAPS_PRESENT" if any(row["gap"] for row in rows) else "BUILT", state=RecordState.PENDING if any(row["gap"] for row in rows) else RecordState.CURRENT, dependencies=dependencies)
        return {"matrix": _dump(matrix), "rows": rows}

    def tool_build_contradiction_matrix(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        facts = self.repository.list_records(case_id, RecordType.FACT, include_stale=False)
        groups: dict[str, list[Any]] = defaultdict(list)
        for fact in facts:
            key = fact.payload.get("subject_key")
            if key:
                groups[str(key)].append(fact)
        conflicts = []
        for key, items in groups.items():
            values = {repr(item.payload.get("value")) for item in items}
            if len(values) > 1:
                conflicts.append({"subject_key": key, "fact_ids": [item.record_id for item in items], "resolution": "UNRESOLVED"})
        matrix = self.repository.create_record(case_id, RecordType.EVIDENCE, {"matrix_type": "CONTRADICTION_MATRIX", "conflicts": conflicts}, {"source": "contradiction-matrix-builder"}, status="CONFLICTS_PRESENT" if conflicts else "NO_EXPLICIT_CONFLICT", state=RecordState.PENDING if conflicts else RecordState.CURRENT, dependencies=[(fact.record_id, "FACT->CONTRADICTION-MATRIX") for fact in facts])
        return {"matrix": _dump(matrix), "conflicts": conflicts}

    def tool_check_cross_case_provenance(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        resolved = []
        denied_or_missing = []
        for identifier in args["record_ids"]:
            try:
                record = self.repository.get_record(case_id, identifier)
            except ScopeDeniedError:
                denied_or_missing.append(identifier)
            else:
                resolved.append({"record_id": record.record_id, "record_type": record.record_type.value, "case_id_matches": True})
        return {"all_in_case": not denied_or_missing, "resolved": resolved, "denied_or_missing": denied_or_missing}
