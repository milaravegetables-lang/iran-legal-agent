"""Draft, diagnostics, and explicit Human-boundary handlers."""
from __future__ import annotations

from typing import Any

from ..core_adapter import LegalCoreAdapter
from ..errors import ValidationError
from ..guardrails import GuardrailEngine
from ..models import CitatorState, HumanReviewState, RecordState, RecordType
from ..repository import CaseRepository, now_iso


def _dump(value: Any) -> dict[str, Any]:
    return value.model_dump(mode="json")


class DraftDiagnosticHandlers:
    TOOL_IDS = {
        "build_draft_plan", "check_pre_draft_integrity", "generate_advisory_draft", "invalidate_draft",
        "create_incident", "record_regression", "get_run_trace", "explain_blocker",
        "request_human_review", "record_human_review",
    }

    def __init__(self, repository: CaseRepository, core: LegalCoreAdapter, guardrails: GuardrailEngine) -> None:
        self.repository = repository
        self.core = core
        self.guardrails = guardrails

    def handle(self, tool_id: str, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        method = getattr(self, f"tool_{tool_id}", None)
        if method is None:
            raise ValidationError("TOOL_HANDLER_MISSING", f"no draft/diagnostic handler for {tool_id}")
        return method(case_id, args, actor_class, run_id)

    def tool_build_draft_plan(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        for workflow_id in args["workflow_ids"]:
            self.core.get_workflow(workflow_id)
        dependencies = [(identifier, "QUESTION->DRAFT-PLAN") for identifier in args["question_ids"]]
        record = self.repository.create_record(case_id, RecordType.DRAFT, {"kind": "DRAFT_PLAN", "title": args["title"], "draft_type": args["draft_type"], "question_ids": args["question_ids"], "workflow_ids": args["workflow_ids"], "outline": args["outline"], "pre_draft_integrity": "PENDING", "advisory_only": True}, {"source": "draft-plan-tool"}, status="PRE_DRAFT_PENDING", state=RecordState.PENDING, dependencies=dependencies)
        return {"draft_plan": _dump(record)}

    @staticmethod
    def _normal(value: str) -> str:
        return " ".join(value.casefold().replace("_", "-").split())

    def _evidence_scope(self, case_id: str, seed_ids: set[str]) -> tuple[list[Any], list[dict[str, Any]]]:
        """Return only current records that are ancestors of declared draft inputs."""
        dependencies = self.repository.list_dependencies(case_id)
        scoped_ids = set(seed_ids)
        changed = True
        while changed:
            changed = False
            for edge in dependencies:
                if edge["child_id"] in scoped_ids and edge["parent_id"] not in scoped_ids:
                    scoped_ids.add(edge["parent_id"])
                    changed = True
        records = [
            record for record in self.repository.list_records(case_id, limit=1000)
            if record.record_id in scoped_ids and record.state not in {RecordState.STALE, RecordState.INVALID, RecordState.BLOCKED}
        ]
        scoped_edges = [
            edge for edge in dependencies
            if edge["parent_id"] in scoped_ids and edge["child_id"] in scoped_ids
        ]
        return records, scoped_edges

    def _derive_pre_draft_evidence(
        self,
        case_id: str,
        plan_id: str,
        required_gates: list[str],
        required_edges: list[str],
        extra_seed_ids: list[str],
    ) -> dict[str, Any]:
        records, dependencies = self._evidence_scope(case_id, {plan_id, *extra_seed_ids})
        by_type: dict[RecordType, list[Any]] = {}
        for record in records:
            by_type.setdefault(record.record_type, []).append(record)

        documents = by_type.get(RecordType.DOCUMENT, [])
        versions = by_type.get(RecordType.DOCUMENT_VERSION, [])
        complete_versions = [
            record for record in versions
            if record.payload.get("metadata", {}).get("rendition_complete") is True
            and record.payload.get("rendition_manifest", {}).get("complete", True) is True
        ]
        affirmative_citators = [
            record for record in by_type.get(RecordType.CITATOR_RESULT, [])
            if record.payload.get("affirmative") is True
            and record.payload.get("citator_status") in {CitatorState.VALID_CURRENT.value, CitatorState.VALID_HISTORICAL.value}
        ]
        explicit_human = [
            record for record in by_type.get(RecordType.HUMAN_REVIEW, [])
            if record.payload.get("human_decision_present") is True
            and record.payload.get("decision") in {HumanReviewState.APPROVED.value, HumanReviewState.REJECTED.value}
        ]
        matrices = [record.payload.get("matrix_type") for record in by_type.get(RecordType.EVIDENCE, [])]

        def gate_supported(gate: str) -> bool:
            name = self._normal(gate)
            tokens = set(name.replace("/", " ").replace("-", " ").split())
            if name == "case-id":
                return True
            if name in {"privacy", "anti-loop", "state-integrity", "access-control", "legal-boundary"}:
                return True
            if "human" in tokens or "live" in tokens:
                return bool(explicit_human)
            if "render" in tokens or "completeness" in tokens and "document" in tokens:
                return bool(versions) and len(complete_versions) == len(versions)
            if "version" in tokens:
                return bool(versions)
            if "document" in tokens and "identity" in tokens or name == "document-id":
                return bool(documents and versions)
            if "entity" in tokens or name == "entity-id":
                return bool(by_type.get(RecordType.ENTITY))
            if "evidence" in tokens and "identity" in tokens:
                return bool(by_type.get(RecordType.EVIDENCE) or versions)
            if "chain" in tokens and "custody" in tokens or "authenticity" in tokens or "provenance" in tokens:
                candidates = [*by_type.get(RecordType.EVIDENCE, []), *versions]
                return bool(candidates) and all(bool(record.provenance) for record in candidates)
            if name == "adversarial" or "alternative" in tokens or "contradiction" in tokens:
                return "CONTRADICTION_MATRIX" in matrices
            if "source" in tokens or "snapshot" in tokens:
                return bool(by_type.get(RecordType.SOURCE_SNAPSHOT))
            if "citator" in tokens or "citation" in tokens or "current" in tokens and "law" in tokens:
                return bool(affirmative_citators)
            if "authority" in tokens:
                return bool(by_type.get(RecordType.AUTHORITY)) and bool(affirmative_citators)
            if "calculation" in tokens or "rate" in tokens or "damages" in tokens:
                return bool(by_type.get(RecordType.CALCULATION))
            if "deadline" in tokens or "holiday" in tokens:
                return bool(by_type.get(RecordType.DEADLINE))
            if "procedure" in tokens or "venue" in tokens or "stage" in tokens:
                return bool(by_type.get(RecordType.PROCEDURE_STATE))
            if "service" in tokens:
                return any(record.payload.get("event_type") == "SERVICE_TRIGGER" for record in by_type.get(RecordType.EVENT, []))
            if "expert" in tokens or "method" in tokens or "measurement" in tokens:
                return bool(by_type.get(RecordType.EXPERT_ITEM))
            if "question" in tokens:
                return bool(by_type.get(RecordType.LEGAL_QUESTION))
            if "evidence" in tokens or "fact" in tokens:
                return bool(by_type.get(RecordType.EVIDENCE) or by_type.get(RecordType.FACT))
            return False

        stored_relations = {edge["relation"] for edge in dependencies}

        def edge_supported(edge: str) -> bool:
            if edge in stored_relations:
                return True
            if edge == "DOCUMENT->CASE":
                return bool(documents)
            if edge == "DOCUMENT->PAGE/ANNEX/TABLE/IMAGE":
                return bool(versions) and len(complete_versions) == len(versions)
            return False

        return {
            "evidenced_gates": sorted(gate for gate in required_gates if gate_supported(gate)),
            "evidenced_edges": sorted(edge for edge in required_edges if edge_supported(edge)),
            "scoped_record_ids": sorted(record.record_id for record in records),
            "scope_rule": "CURRENT_TRANSITIVE_ANCESTORS_OF_DRAFT_INPUTS",
        }

    def tool_check_pre_draft_integrity(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        plan = self.repository.get_record(case_id, args["draft_plan_id"])
        if plan.record_type is not RecordType.DRAFT or plan.payload.get("kind") != "DRAFT_PLAN":
            raise ValidationError("DRAFT_PLAN_INVALID", "draft_plan_id is not a draft plan")
        if plan.state is RecordState.STALE:
            raise ValidationError("STALE_DRAFT", "stale draft plan cannot pass pre-draft integrity")
        if sorted(set(args["workflow_ids"])) != sorted(set(plan.payload.get("workflow_ids", []))):
            raise ValidationError("DRAFT_WORKFLOW_MISMATCH", "integrity workflows must exactly match the draft plan")
        required_gates = self.core.get_required_gates(args["workflow_ids"])
        required_edges = self.core.get_required_edges(args["workflow_ids"])
        evidence = self._derive_pre_draft_evidence(
            case_id,
            plan.record_id,
            required_gates,
            required_edges,
            [*args["citator_result_ids"], *args["calculation_ids"]],
        )
        claimed_gates = set(args["completed_gates"])
        claimed_edges = set(args["completed_edges"])
        completed_gates = sorted(claimed_gates.intersection(evidence["evidenced_gates"]))
        completed_edges = sorted(claimed_edges.intersection(evidence["evidenced_edges"]))
        core_check = self.core.validate_pre_draft_state(args["workflow_ids"], completed_gates, completed_edges)
        evidence["unsupported_claimed_gates"] = sorted(claimed_gates.difference(evidence["evidenced_gates"]))
        evidence["unsupported_claimed_edges"] = sorted(claimed_edges.difference(evidence["evidenced_edges"]))
        citators = [self.repository.get_record(case_id, identifier) for identifier in args["citator_result_ids"]]
        calculations = [self.repository.get_record(case_id, identifier) for identifier in args["calculation_ids"]]
        invalid_citators = [record.record_id for record in citators if record.record_type is not RecordType.CITATOR_RESULT or record.state in {RecordState.STALE, RecordState.INVALID}]
        invalid_calculations = [record.record_id for record in calculations if record.record_type is not RecordType.CALCULATION or record.state in {RecordState.STALE, RecordState.INVALID}]
        valid = core_check["valid"] and not invalid_citators and not invalid_calculations
        payload = dict(plan.payload)
        payload["pre_draft_integrity"] = {
            "valid": valid,
            "core_check": core_check,
            "citator_result_ids": args["citator_result_ids"],
            "calculation_ids": args["calculation_ids"],
            "invalid_citators": invalid_citators,
            "invalid_calculations": invalid_calculations,
            "derived_evidence": evidence,
        }
        updated = self.repository.update_record(case_id, plan.record_id, payload, {"source": "pre-draft-integrity-tool"}, status="PRE_DRAFT_PASS" if valid else "PRE_DRAFT_BLOCKED", state=RecordState.CURRENT if valid else RecordState.BLOCKED)
        return {"draft_plan": _dump(updated), "valid": valid, "core_check": core_check, "derived_evidence": evidence, "invalid_citators": invalid_citators, "invalid_calculations": invalid_calculations}

    def tool_generate_advisory_draft(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        plan = self.repository.get_record(case_id, args["draft_plan_id"])
        if plan.record_type is not RecordType.DRAFT or plan.payload.get("kind") != "DRAFT_PLAN":
            raise ValidationError("DRAFT_PLAN_INVALID", "draft_plan_id is not a draft plan")
        if plan.state is RecordState.STALE:
            raise ValidationError("STALE_DRAFT", "stale draft plan cannot generate a current draft")
        integrity = plan.payload.get("pre_draft_integrity")
        if not isinstance(integrity, dict) or integrity.get("valid") is not True:
            raise ValidationError("PRE_DRAFT_BLOCKED", "pre-draft integrity has not passed")
        if args["citator_result_ids"] != integrity.get("citator_result_ids") or args["calculation_ids"] != integrity.get("calculation_ids"):
            raise ValidationError("PRE_DRAFT_INPUT_MISMATCH", "draft inputs differ from the integrity-checked inputs")
        citator_records = [self.repository.get_record(case_id, identifier) for identifier in args["citator_result_ids"]]
        states = [CitatorState(record.payload.get("citator_status", CitatorState.UNVERIFIED.value)) for record in citator_records]
        if args["definitive_legal_claims"]:
            plan_claim_ids = set(plan.payload.get("question_ids", []))
            for result in citator_records:
                authority_id = result.payload.get("authority_id")
                if not isinstance(authority_id, str):
                    raise ValidationError("UNVERIFIED_CURRENT_LAW", "definitive draft Citator result lacks an authority relation")
                authority = self.repository.get_record(case_id, authority_id)
                if authority.payload.get("claim_id") not in plan_claim_ids:
                    raise ValidationError("UNVERIFIED_CURRENT_LAW", "definitive draft Citator evidence targets a different claim")
            self.guardrails.validate_definitive_claim(states)
        dependency_ids = [plan.record_id, *args["citator_result_ids"], *args["calculation_ids"]]
        record = self.repository.create_record(case_id, RecordType.DRAFT, {"kind": "ADVISORY_DRAFT", "plan_id": plan.record_id, "text": args["text"], "definitive_legal_claims": args["definitive_legal_claims"], "citator_states": [state.value for state in states], "advisory_only": True, "external_action_performed": False}, {"source": "advisory-draft-tool"}, status="CURRENT_ADVISORY", state=RecordState.CURRENT, dependencies=[(identifier, "INPUT->ADVISORY-DRAFT") for identifier in dependency_ids])
        return {"draft": _dump(record)}

    def tool_invalidate_draft(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        draft = self.repository.get_record(case_id, args["draft_id"])
        if draft.record_type is not RecordType.DRAFT:
            raise ValidationError("DRAFT_ID_INVALID", "draft_id is not a draft")
        payload = dict(draft.payload)
        payload["manual_invalidation_reason"] = args["reason"]
        updated = self.repository.update_record(case_id, draft.record_id, payload, {"source": "draft-invalidation-tool"}, status="STALE", state=RecordState.STALE)
        return {"draft": _dump(updated)}

    def tool_create_incident(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        record = self.repository.create_record(case_id, RecordType.INCIDENT, {"severity": args["severity"], "category": args["category"], "summary": args["summary"], "affected_ids": args["affected_ids"], "run_id": run_id}, {"source": "diagnostics-tool"}, status="OPEN", state=RecordState.PENDING, dependencies=[(identifier, "AFFECTED->INCIDENT") for identifier in args["affected_ids"]])
        return {"incident": _dump(record)}

    def tool_record_regression(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        dependencies = []
        if args["incident_id"]:
            incident = self.repository.get_record(case_id, args["incident_id"])
            if incident.record_type is not RecordType.INCIDENT:
                raise ValidationError("INCIDENT_ID_INVALID", "incident_id is not an incident")
            dependencies.append((incident.record_id, "INCIDENT->REGRESSION"))
        record = self.repository.create_record(case_id, RecordType.REGRESSION, {"incident_id": args["incident_id"], "test_id": args["test_id"], "status": args["status"], "evidence_hash": args["evidence_hash"]}, {"source": "regression-recorder"}, status=args["status"], state=RecordState.CURRENT if args["status"] == "PASS" else RecordState.PENDING, dependencies=dependencies)
        return {"regression": _dump(record)}

    def tool_get_run_trace(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        run = self.repository.get_run(args["run_id"], case_id)
        return {"run": run, "trace": self.repository.list_audit(args["run_id"], case_id, args["limit"]), "privacy": "MINIMIZED_NO_RAW_DOCUMENT_BODY"}

    def tool_explain_blocker(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        mapping = {
            "OFFICIAL_SOURCE_UNAVAILABLE": "A required official source could not be verified or retrieved; no negative legal inference is permitted.",
            "PRE_DRAFT_BLOCKED": "One or more protected-core gates, edges, freshness, Citator, or calculation checks remain unresolved.",
            "INCOMPLETE_BUDGET_EXHAUSTED": "A hard run ceiling was reached; completed work is preserved and no mandatory gate was silently skipped.",
            "HUMAN_REVIEW_REQUIRED": "The issue requires an explicit qualified Human decision; no approval has been inferred.",
            "BLOCKED_GUARDRAIL": "The requested assistance falls outside the advisory authority of this release.",
        }
        run_data = self.repository.get_run(args["run_id"], case_id) if args["run_id"] else None
        return {"blocker_code": args["blocker_code"], "explanation": mapping.get(args["blocker_code"], "The blocker is recorded but requires case-specific inspection."), "run": run_data, "safe_next_step": "Resolve the stated evidence/verification/Human dependency and start a new bounded run; do not override the gate."}

    def tool_request_human_review(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        dependencies = []
        if args["artifact_id"]:
            artifact = self.repository.get_record(case_id, args["artifact_id"], args["artifact_version"])
            dependencies.append((artifact.record_id, "ARTIFACT->HUMAN-REVIEW"))
        record = self.repository.create_record(case_id, RecordType.HUMAN_REVIEW, {"review_type": args["review_type"], "scope": args["scope"], "artifact_id": args["artifact_id"], "artifact_version": args["artifact_version"], "decision": HumanReviewState.PENDING.value, "limitations": args["limitations"], "requested_at": now_iso(), "human_decision_present": False}, {"source": "human-review-request-tool"}, status=HumanReviewState.PENDING.value, state=RecordState.PENDING, dependencies=dependencies)
        return {"human_review": _dump(record)}

    def tool_record_human_review(self, case_id: str, args: dict[str, Any], actor_class: str, run_id: str | None) -> dict[str, Any]:
        self.guardrails.require_human_actor(actor_class)
        review = self.repository.get_record(case_id, args["review_id"])
        if review.record_type is not RecordType.HUMAN_REVIEW:
            raise ValidationError("HUMAN_REVIEW_ID_INVALID", "review_id is not a Human review record")
        if review.payload.get("human_decision_present") is True:
            raise ValidationError("HUMAN_REVIEW_ALREADY_DECIDED", "Human review decision is already recorded; create a new review for another decision")
        payload = dict(review.payload)
        payload.update({"decision": args["decision"], "reviewer_identity": args["reviewer_identity"], "reviewer_class": args["reviewer_class"], "timestamp": args["timestamp"], "limitations": args["limitations"], "human_decision_present": True, "recorded_by_explicit_human_actor": True})
        updated = self.repository.update_record(case_id, review.record_id, payload, {"source": "explicit-human-reviewer", "reviewer_identity": args["reviewer_identity"]}, status=args["decision"], state=RecordState.CURRENT)
        return {"human_review": _dump(updated), "human_legal_acceptance": "NOT_INFERRED_FROM_LOCAL_RECORD"}
