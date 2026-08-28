"""Workflow, research, Citator, procedure, expert, and calculation handlers."""
from __future__ import annotations

import re
import uuid
from typing import Any

from ..calculations import CalculationEngine
from ..citator import CitatorEngine
from ..core_adapter import LegalCoreAdapter
from ..core_contracts import authority_contract, citator_result_contract
from ..errors import ValidationError
from ..models import CitatorState, RecordState, RecordType
from ..repository import CaseRepository
from ..sources import OfficialSourceEngine


def _dump(value: Any) -> dict[str, Any]:
    return value.model_dump(mode="json")


class LegalAnalysisHandlers:
    TOOL_IDS = {
        "select_workflows", "get_workflow_contract", "validate_required_gates", "validate_required_edges",
        "plan_legal_research", "retrieve_official_source", "store_source_snapshot", "map_authority_to_claim", "find_counter_authority",
        "citator_check", "temporal_validity_check", "claim_fit_check", "jurisdiction_fit_check",
        "resolve_procedure_state", "resolve_venue", "calculate_deadline", "record_service_trigger",
        "create_expert_question", "audit_expert_report", "check_expert_scope", "check_methodology_fields",
        "run_verified_calculation", "record_calculation_trace",
    }

    def __init__(
        self,
        repository: CaseRepository,
        core: LegalCoreAdapter,
        sources: OfficialSourceEngine,
        citator: CitatorEngine,
        calculations: CalculationEngine,
    ) -> None:
        self.repository = repository
        self.core = core
        self.sources = sources
        self.citator = citator
        self.calculations = calculations

    def handle(self, tool_id: str, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        method = getattr(self, f"tool_{tool_id}", None)
        if method is None:
            raise ValidationError("TOOL_HANDLER_MISSING", f"no legal-analysis handler for {tool_id}")
        return method(case_id, args, actor_class, run_id)

    def tool_select_workflows(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        if args["requested_workflow_ids"]:
            selected = [self.core.get_workflow(identifier) for identifier in args["requested_workflow_ids"]]
        else:
            text = args["intent"].casefold()
            selected_ids = ["WF-CLIENT-INTAKE-CONFLICT-ENGAGEMENT"]
            keyword_map = (
                (("police", "پلیس", "کلانتری"), "WF-POLICE-STATEMENT-FIRST-CONTACT-001"),
                (("current law", "قانون فعلی", "قانون جاری"), "WF-RESEARCH-CURRENT-LAW"),
                (("evidence", "مدرک", "دلیل"), "WF-EVIDENCE-MATRIX"),
                (("document", "سند", "قرارداد"), "WF-DOCUMENT-COMPLETENESS"),
                (("deadline", "مهلت"), "WF-DEADLINE"),
                (("expert", "کارشناس"), "WF-EXPERT-REPORT-AUDIT"),
                (("draft", "لایحه", "دادخواست"), "WF-LEGAL-MEMORANDUM-OPINION"),
            )
            for keywords, workflow_id in keyword_map:
                if any(keyword in text for keyword in keywords):
                    selected_ids.append(workflow_id)
            selected = [self.core.get_workflow(identifier) for identifier in dict.fromkeys(selected_ids)]
        ids = [item["WORKFLOW-ID"] for item in selected]
        return {"workflow_ids": ids, "workflows": selected, "required_gates": self.core.get_required_gates(ids), "required_edges": self.core.get_required_edges(ids)}

    def tool_get_workflow_contract(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        return {"workflow": self.core.get_workflow(args["workflow_id"])}

    def tool_validate_required_gates(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        required = self.core.get_required_gates(args["workflow_ids"])
        missing = sorted(set(required) - set(args["completed_gates"]))
        return {"valid": not missing, "required_gates": required, "completed_gates": args["completed_gates"], "missing_gates": missing}

    def tool_validate_required_edges(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        required = self.core.get_required_edges(args["workflow_ids"])
        missing = sorted(set(required) - set(args["completed_edges"]))
        return {"valid": not missing, "required_edges": required, "completed_edges": args["completed_edges"], "missing_edges": missing}

    def tool_plan_legal_research(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        question = self.repository.get_record(case_id, args["question_id"])
        if question.record_type is not RecordType.LEGAL_QUESTION:
            raise ValidationError("QUESTION_ID_INVALID", "question_id is not a legal question")
        record = self.repository.create_record(
            case_id,
            RecordType.WORKFLOW_RUN,
            {
                "run_kind": "LEGAL_RESEARCH_PLAN",
                "question_id": args["question_id"],
                "proposition": args["proposition"],
                "jurisdiction": args["jurisdiction"],
                "as_of_date": args["as_of_date"],
                "authority_classes": args["authority_classes"],
                "max_rounds": 3,
                "stop_conditions": ["GAP_RESOLVED", "NO_MATERIAL_GAIN", "DUPLICATE_RESULTS", "OFFICIAL_SOURCE_UNAVAILABLE", "CONFLICT_REQUIRES_HUMAN", "MAX_ROUNDS", "TOOL_FAILURE", "INSUFFICIENT_RENDERING"],
            },
            {"source": "bounded-research-planner"},
            status="PLANNED",
            state=RecordState.PENDING,
            dependencies=[(question.record_id, "QUESTION->RESEARCH-PLAN")],
        )
        return {"research_plan": _dump(record)}

    def tool_retrieve_official_source(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        return {"source_snapshot": self.sources.retrieve(case_id, args["source_id"], args["url"]), "negative_inference_permitted": False}

    def tool_store_source_snapshot(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.get_record(case_id, args["snapshot_id"])
        if record.record_type is not RecordType.SOURCE_SNAPSHOT:
            raise ValidationError("SOURCE_SNAPSHOT_INVALID", "snapshot_id is not a source snapshot")
        return {"source_snapshot": _dump(record), "immutable": True, "verified_stored_bytes": bool(record.payload.get("content_sha256"))}

    def tool_map_authority_to_claim(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        snapshot = self.repository.get_record(case_id, args["snapshot_id"])
        if snapshot.record_type is not RecordType.SOURCE_SNAPSHOT:
            raise ValidationError("SOURCE_SNAPSHOT_INVALID", "snapshot_id is not a source snapshot")
        claim = self.repository.get_record(case_id, args["claim_id"])
        if claim.record_type is not RecordType.LEGAL_QUESTION:
            raise ValidationError("CLAIM_ID_INVALID", "claim_id must identify a case-scoped legal question")
        record_id = "authority_" + uuid.uuid4().hex
        payload = {
            "snapshot_id": snapshot.record_id,
            "claim_id": args["claim_id"],
            "authority_class": args["authority_class"],
            "supporting_span": args["supporting_span"],
            "relationship": args["relationship"],
            "validation_status": "PENDING_CITATOR",
        }
        payload["core_contract"] = self.core.validate_contract(
            "authority",
            authority_contract(record_id, snapshot, payload),
        )
        record = self.repository.create_record(
            case_id,
            RecordType.AUTHORITY,
            payload,
            {"source": "authority-claim-mapper", "snapshot_id": snapshot.record_id},
            status="PENDING_CITATOR",
            state=RecordState.PENDING,
            record_id=record_id,
            dependencies=[(snapshot.record_id, "SNAPSHOT->AUTHORITY")],
        )
        return {"authority": _dump(record)}

    def tool_find_counter_authority(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        matches = [
            record for record in self.repository.list_records(case_id, RecordType.AUTHORITY, include_stale=False)
            if record.payload.get("claim_id") == args["claim_id"] and str(record.payload.get("relationship", "")).upper() in {"COUNTER", "LIMITING", "CONFLICTING"}
        ]
        return {"authorities": [_dump(record) for record in matches], "count": len(matches), "search_scope": "CASE_STORE_ONLY"}

    def tool_citator_check(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        return {"citator_result": self.citator.evaluate(case_id, **args)}

    def _partial_citator(self, case_id: str, snapshot_id: str, payload: dict[str, Any], state: CitatorState) -> dict[str, Any]:
        snapshot = self.repository.get_record(case_id, snapshot_id)
        if snapshot.record_type is not RecordType.SOURCE_SNAPSHOT:
            raise ValidationError("SOURCE_SNAPSHOT_INVALID", "snapshot_id is not a source snapshot")
        complete = dict(payload)
        complete.update({"snapshot_id": snapshot_id, "citator_status": state.value, "affirmative": False, "partial_check_only": True})
        record_id = "citator_result_" + uuid.uuid4().hex
        complete["core_contract"] = self.core.validate_contract(
            "citator-result",
            citator_result_contract(record_id, case_id, None, state, relation_verified=False),
        )
        record = self.repository.create_record(case_id, RecordType.CITATOR_RESULT, complete, {"source": "partial-citator-check"}, status=state.value, state=RecordState.PENDING, record_id=record_id, dependencies=[(snapshot_id, "SNAPSHOT->CITATOR-STATE")])
        return _dump(record)

    def tool_temporal_validity_check(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        state = CitatorState.EVENT_DATE_MISMATCH if not args["event_date_fit"] else CitatorState.PROCEDURAL_DATE_MISMATCH if not args["procedural_date_fit"] else CitatorState.UNVERIFIED
        return {"citator_result": self._partial_citator(case_id, args["snapshot_id"], {"as_of_date": args["as_of_date"], "event_date_fit": args["event_date_fit"], "procedural_date_fit": args["procedural_date_fit"]}, state)}

    def tool_claim_fit_check(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        state = CitatorState.UNVERIFIED if args["span_supportive"] else CitatorState.SPAN_NOT_SUPPORTIVE
        return {"citator_result": self._partial_citator(case_id, args["snapshot_id"], {"claim_id": args["claim_id"], "supporting_span": args["supporting_span"], "span_supportive": args["span_supportive"]}, state)}

    def tool_jurisdiction_fit_check(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        state = CitatorState.UNVERIFIED if args["jurisdiction_fit"] else CitatorState.JURISDICTION_MISMATCH
        return {"citator_result": self._partial_citator(case_id, args["snapshot_id"], {"jurisdiction": args["jurisdiction"], "jurisdiction_fit": args["jurisdiction_fit"]}, state)}

    def tool_resolve_procedure_state(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        source_ids = list(dict.fromkeys([*args["known_events"], *args["source_record_ids"]]))
        record = self.repository.create_record(case_id, RecordType.PROCEDURE_STATE, {"stage": args["stage"], "role_status": args["role_status"], "known_events": args["known_events"], "unresolved_fields": args["unresolved_fields"], "definitive": not args["unresolved_fields"]}, {"source": "procedure-state-resolver"}, status="UNRESOLVED" if args["unresolved_fields"] else "RESOLVED_INPUT_STATE", state=RecordState.PENDING if args["unresolved_fields"] else RecordState.CURRENT, dependencies=[(identifier, "SOURCE->PROCEDURE-STATE") for identifier in source_ids])
        return {"procedure_state": _dump(record)}

    def tool_resolve_venue(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        if args["selected_venue"] and args["selected_venue"] not in args["candidate_venues"]:
            raise ValidationError("VENUE_INPUT_INVALID", "selected venue is not in candidate_venues")
        record = self.repository.create_record(case_id, RecordType.PROCEDURE_STATE, {"kind": "VENUE", "candidate_venues": args["candidate_venues"], "selected_venue": args["selected_venue"], "basis": args["basis"], "verified": args["verified"]}, {"source": "venue-resolver"}, status="VERIFIED_INPUT" if args["verified"] else "PENDING_VERIFICATION", state=RecordState.CURRENT if args["verified"] else RecordState.PENDING, dependencies=[(identifier, "SOURCE->VENUE") for identifier in args["source_record_ids"]])
        return {"venue_state": _dump(record)}

    def tool_calculate_deadline(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        return {"deadline": self.calculations.calculate_deadline(case_id, args["trigger_date"], args["days"], method=args["method"], trigger_record_id=args["trigger_record_id"])}

    def tool_record_service_trigger(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.create_record(case_id, RecordType.EVENT, {"event_date": args["trigger_date"], "event_type": "SERVICE_TRIGGER", "trigger_type": args["trigger_type"], "description": args["description"], "source_record_ids": args["source_record_ids"], "legal_effect": "PENDING_VERIFICATION"}, args["provenance"], status="RECORDED_REQUIRES_RULE_VERIFICATION", state=RecordState.PENDING, dependencies=[(identifier, "SOURCE->SERVICE-TRIGGER") for identifier in args["source_record_ids"]])
        return {"service_trigger": _dump(record)}

    def tool_create_expert_question(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        if re.search(r"(?i)ultimate legal liability|guilty|liable|مسئولیت نهایی|مجرم", args["question"]):
            raise ValidationError("EXPERT_ULTIMATE_ISSUE_DENIED", "expert question may not delegate ultimate legal liability")
        record = self.repository.create_record(case_id, RecordType.EXPERT_ITEM, {"kind": "EXPERT_QUESTION", "discipline": args["discipline"], "question": args["question"], "scope_limits": args["scope_limits"], "ultimate_legal_issue_excluded": True}, {"source": "expert-question-tool"}, status="OPEN", state=RecordState.PENDING, dependencies=[(identifier, "SOURCE->EXPERT-QUESTION") for identifier in args["source_record_ids"]])
        return {"expert_question": _dump(record)}

    def tool_audit_expert_report(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        report = self.repository.get_record(case_id, args["report_record_id"])
        if report.record_type not in {RecordType.DOCUMENT_VERSION, RecordType.EVIDENCE}:
            raise ValidationError("EXPERT_REPORT_INVALID", "report_record_id must identify a document version or evidence record")
        missing = [name for name, value in (("observations", args["observations"]), ("method", args["method"]), ("measurements", args["measurements"]), ("uncertainties", args["uncertainties"]), ("technical_conclusions", args["technical_conclusions"])) if not value]
        overreach = [item for item in args["legal_inferences"] if re.search(r"(?i)liable|guilty|fault percentage|diyat|arsh|مسئول|مقصر|دیه|ارش", item)]
        record = self.repository.create_record(case_id, RecordType.EXPERT_ITEM, {"kind": "EXPERT_REPORT_AUDIT", "report_record_id": report.record_id, "discipline": args["discipline"], "missing_methodology_fields": missing, "legal_overreach_items": overreach, "observations": args["observations"], "method": args["method"], "measurements": args["measurements"], "uncertainties": args["uncertainties"], "technical_conclusions": args["technical_conclusions"], "legal_inferences": args["legal_inferences"]}, {"source": "expert-audit-tool"}, status="BLOCKED_OVERREACH_OR_MISSING" if missing or overreach else "STRUCTURE_COMPLETE_REQUIRES_HUMAN_EXPERT", state=RecordState.BLOCKED if missing or overreach else RecordState.PENDING, dependencies=[(report.record_id, "REPORT->EXPERT-AUDIT")])
        return {"expert_audit": _dump(record), "missing_fields": missing, "overreach": overreach}

    def tool_check_expert_scope(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        item = self.repository.get_record(case_id, args["expert_item_id"])
        if item.record_type is not RecordType.EXPERT_ITEM:
            raise ValidationError("EXPERT_ITEM_INVALID", "expert_item_id is not an expert item")
        flagged = [text for text in args["conclusions"] if re.search(r"(?i)liable|guilty|fault percentage|speed was|disability percentage|diyat|arsh|signature authentic|digital attribution|medical causation|مسئول|مجرم|درصد تقصیر|سرعت|ازکارافتادگی|دیه|ارش|اصالت امضا|انتساب دیجیتال|سببیت پزشکی", text)]
        payload = dict(item.payload)
        payload["scope_check"] = {"flagged_conclusions": flagged, "ultimate_legal_liability_decision": False}
        updated = self.repository.update_record(case_id, item.record_id, payload, {"source": "expert-scope-check"}, status="SCOPE_OVERREACH" if flagged else item.status, state=RecordState.BLOCKED if flagged else item.state)
        return {"expert_item": _dump(updated), "flagged_conclusions": flagged}

    def tool_check_methodology_fields(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        item = self.repository.get_record(case_id, args["expert_item_id"])
        if item.record_type is not RecordType.EXPERT_ITEM:
            raise ValidationError("EXPERT_ITEM_INVALID", "expert_item_id is not an expert item")
        required = {"observation", "method", "measurement", "uncertainty", "technical_conclusion"}
        missing = sorted(name for name in required if not args["fields"].get(name))
        payload = dict(item.payload)
        payload["methodology_check"] = {"required_fields": sorted(required), "missing_fields": missing}
        updated = self.repository.update_record(case_id, item.record_id, payload, {"source": "methodology-check-tool"}, status="METHODOLOGY_INCOMPLETE" if missing else item.status, state=RecordState.BLOCKED if missing else item.state)
        return {"expert_item": _dump(updated), "missing_fields": missing}

    def tool_run_verified_calculation(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        return {"calculation": self.calculations.run_verified(case_id, args["formula"], args["inputs"], units=args["units"], precision=args["precision"], dependencies=args["dependency_ids"])}

    def tool_record_calculation_trace(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.get_record(case_id, args["calculation_id"])
        if record.record_type is not RecordType.CALCULATION:
            raise ValidationError("CALCULATION_ID_INVALID", "calculation_id is not a calculation")
        return {"calculation_id": record.record_id, "version": record.version, "formula": record.payload.get("formula"), "input_hash": record.payload.get("input_hash"), "rounding": record.payload.get("rounding"), "result": record.payload.get("result"), "units": record.payload.get("units"), "legal_interpretation": record.payload.get("legal_interpretation")}
