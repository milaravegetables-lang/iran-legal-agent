"""Governed workflow router: proposal → policy → audit → result."""

from __future__ import annotations

import uuid
from typing import Any

from iran_legal_agent.repository import CaseRepository, sha_json

from . import ROUTING_POLICY_VERSION, ROUTING_STAGE
from .features import normalize_intake
from .index import load_routing_index
from .policy import auto_route, explicit_route

AUDIT_EVENT_TYPE = "WORKFLOW_ROUTING_DECIDED"


class GovernedWorkflowRouter:
    def __init__(self, repository: CaseRepository, *, actor_class: str = "LEGAL_OPERATOR") -> None:
        self.repository = repository
        self.actor_class = actor_class
        self.index = load_routing_index()

    def route(self, case_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        proposal_id = "routing_proposal_" + uuid.uuid4().hex
        intake = normalize_intake(payload)
        proposal_hash = sha_json(
            {
                "kind": "WORKFLOW_ROUTING",
                "case_id": case_id,
                "intent": intake.intent,
                "tags": sorted(intake.tags),
                "requested_workflow_ids": list(intake.requested_workflow_ids),
                "policy_version": ROUTING_POLICY_VERSION,
                "registry_sha256": self.index.registry_sha256,
            }
        )

        try:
            self.repository.get_case(case_id)
        except Exception as exc:  # noqa: BLE001
            audit_id = self.repository.record_audit(
                case_id=None,
                run_id=None,
                actor_class=self.actor_class,
                event_type=AUDIT_EVENT_TYPE,
                subject_id=proposal_id,
                details={
                    "status": "FAIL_CLOSED",
                    "error_code": getattr(exc, "code", "SCOPE_DENIED_OR_NOT_FOUND"),
                    "proposal_sha256": proposal_hash,
                    "external_action": False,
                },
            )
            return {
                "ok": False,
                "error": {
                    "code": getattr(exc, "code", "SCOPE_DENIED_OR_NOT_FOUND"),
                    "message": "case is unavailable in the requested scope",
                },
                "audit_event_id": audit_id,
                "proposal_id": proposal_id,
            }

        run_id = self.repository.create_run(
            case_id,
            proposal_hash,
            {"kind": "WORKFLOW_ROUTING", "policy_version": ROUTING_POLICY_VERSION},
        )
        decision = (
            explicit_route(self.index, intake)
            if intake.requested_workflow_ids
            else auto_route(self.index, intake)
        )
        selected_ids = [item.workflow_id for item in decision.selected]
        audit_id = self.repository.record_audit(
            case_id=case_id,
            run_id=run_id,
            actor_class=self.actor_class,
            event_type=AUDIT_EVENT_TYPE,
            subject_id=proposal_id,
            details={
                "status": "PASS",
                "policy_decision": "FALLBACK" if decision.fallback else "ALLOW",
                "proposal_sha256": proposal_hash,
                "selected_count": len(selected_ids),
                "eligible_count": len(decision.eligible_ids),
                "excluded_count": len(decision.excluded),
                "fallback": decision.fallback,
                "mode": decision.mode,
                "policy_version": ROUTING_POLICY_VERSION,
                "registry_sha256": self.index.registry_sha256,
                "external_action": False,
            },
        )
        self.repository.update_run(
            run_id,
            case_id,
            "COMPLETED",
            {
                "selected_workflow_ids": selected_ids,
                "fallback_status": decision.fallback_status,
                "policy_version": ROUTING_POLICY_VERSION,
            },
        )
        return {
            "ok": True,
            "routing_run_id": run_id,
            "correlation_id": run_id,
            "proposal_id": proposal_id,
            "case_id": case_id,
            "normalized_features": intake.to_dict(),
            "eligible_workflow_ids": decision.eligible_ids,
            "excluded_workflow_ids": [item.to_dict() for item in decision.excluded],
            "selected_workflow_ids": selected_ids,
            "selections": [item.to_dict() for item in decision.selected],
            "fallback_status": decision.fallback_status,
            "policy_validation": decision.validation,
            "registry_sha256": self.index.registry_sha256,
            "routing_policy_version": ROUTING_POLICY_VERSION,
            "routing_stage": ROUTING_STAGE,
            "audit_event_id": audit_id,
            "execution_path": "INTAKE->FEATURES->POLICY->AUDIT",
        }
