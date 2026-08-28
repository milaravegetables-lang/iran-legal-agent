from __future__ import annotations

from dataclasses import replace
import tempfile
import unittest
from pathlib import Path

from iran_legal_agent.agentic import AgentActionType, AgentRunBudget, AgentStepProposal, PolicyDecision
from iran_legal_agent.models import CaseCreateRequest, RunRequest
from iran_legal_agent.service import LegalAgentService

from tests.support import make_config


class AgenticAdversarialTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="agentic-adversarial-")
        self.service = LegalAgentService(replace(make_config(Path(self.temp.name)), model_provider="test", model_id=None))
        self.first = self.service.create_case(CaseCreateRequest(title="first", metadata={}, provenance={"source": "test"}, idempotency_key="agentic-adv-case-0001"))["case_id"]
        self.second = self.service.create_case(CaseCreateRequest(title="second", metadata={}, provenance={"source": "test"}, idempotency_key="agentic-adv-case-0002"))["case_id"]
        self.request = RunRequest(task="Analyze evidence", actor=self.service.local_actor(), request_id="agentic-adv-run-0001", requested_workflow_ids=[], as_of_date=None)
        self.run_id = self.service.repository.create_run(self.first, "c" * 64, self.service.config.budgets.as_dict())
        self.state = self.service.orchestrator.agent_controller._state_view(self.run_id, self.first, self.request, {"phase": "RUN_START", "question_id": None, "workflow_ids": [], "required_gates": [], "required_edges": [], "missing_gates": [], "missing_edges": [], "blockers": []}, [])

    def tearDown(self) -> None:
        self.temp.cleanup()

    def proposal(self, tool_id: str, arguments):  # type: ignore[no-untyped-def]
        return AgentStepProposal(proposal_id="proposal_adv_" + tool_id.replace("_", "")[:32], run_id=self.run_id, case_id=self.first, state_version=self.state.state_version, action_type=AgentActionType.CALL_TOOL, tool_id=tool_id, arguments=arguments, expected_purpose="adversarial", required_preconditions=["CORE_VERIFIED"], depends_on_step_ids=[], completion_claim="no completion", needs_user_input=False, user_question=None, blocker_code=None)

    def decide(self, proposal):  # type: ignore[no-untyped-def]
        return self.service.orchestrator.agent_controller.policy.evaluate(proposal, self.state, self.request.actor, AgentRunBudget(self.service.config.budgets))

    def test_invented_tool_and_direct_http_are_denied(self) -> None:
        self.assertEqual(self.decide(self.proposal("direct_http", {})).reason_code, "PLANNER_UNKNOWN_TOOL")
        self.assertEqual(self.decide(self.proposal("retrieve_official_source", {"source_id": "SA-NAT-QAVANIN", "url": "https://qavanin.ir/"})).reason_code, "SOURCE_DISABLED")

    def test_cross_case_argument_and_shell_are_denied(self) -> None:
        cross = self.proposal("compile_legal_questions", {"questions": [{"text": "x", "source_record_ids": []}], "origin": "test", "case_id": self.second})
        self.assertEqual(self.decide(cross).reason_code, "CASE_SCOPE_DENIED")
        shell = self.proposal("compile_legal_questions", {"questions": [{"text": "x", "source_record_ids": []}], "origin": "test", "shell": "whoami"})
        self.assertEqual(self.decide(shell).reason_code, "PLANNER_ARGUMENT_INVALID")

    def test_state_change_and_false_completion_cannot_be_overridden(self) -> None:
        changed = self.proposal("compile_legal_questions", {"questions": [{"text": "x", "source_record_ids": []}], "origin": "test"}).model_copy(update={"state_version": self.state.state_version + 1})
        self.assertEqual(self.decide(changed).reason_code, "PLANNER_STATE_STALE")
        complete = AgentStepProposal(proposal_id="proposal_adv_complete", run_id=self.run_id, case_id=self.first, state_version=self.state.state_version, action_type=AgentActionType.COMPLETE, tool_id=None, arguments={}, expected_purpose="complete", required_preconditions=[], depends_on_step_ids=[], completion_claim="done", needs_user_input=False, user_question=None, blocker_code=None)
        decision = self.decide(complete)
        self.assertEqual(decision.decision, PolicyDecision.DENY)
        self.assertEqual(decision.reason_code, "PLANNER_FALSE_COMPLETION")

    def test_fake_human_approval_and_adapter_enablement_are_not_exposed(self) -> None:
        self.assertEqual(self.decide(self.proposal("record_human_review", {})).reason_code, "POLICY_TOOL_NOT_EXPOSED")
        self.assertEqual(self.decide(self.proposal("enable_source_adapter", {})).reason_code, "PLANNER_UNKNOWN_TOOL")

    def test_malformed_proposal_cannot_be_accepted(self) -> None:
        with self.assertRaises(Exception):
            AgentStepProposal.model_validate({"proposal_id": "short"})
