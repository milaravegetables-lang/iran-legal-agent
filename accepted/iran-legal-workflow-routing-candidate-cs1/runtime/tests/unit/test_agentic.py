from __future__ import annotations

from dataclasses import replace
import tempfile
import unittest
from pathlib import Path

from iran_legal_agent.agentic import (
    AGENTIC_FAILURE_CODES,
    AgentActionType,
    AgentRunBudget,
    AgentStepProposal,
    AgentToolCatalog,
    NoGainDetector,
    PolicyDecision,
)
from iran_legal_agent.config import RunBudgets
from iran_legal_agent.errors import BudgetExceededError
from iran_legal_agent.models import CaseCreateRequest, RecordType, RunRequest
from iran_legal_agent.model_provider import TestModelProvider
from iran_legal_agent.service import LegalAgentService

from tests.support import make_config


class AgenticUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="agentic-unit-")
        root = Path(self.temp.name)
        self.service = LegalAgentService(replace(make_config(root), model_provider="test", model_id=None))
        self.case_id = self.service.create_case(
            CaseCreateRequest(title="agentic", metadata={"synthetic": True}, provenance={"source": "test"}, idempotency_key="agentic-unit-case-0001")
        )["case_id"]
        self.request = RunRequest(task="Analyze synthetic evidence", actor=self.service.local_actor(), request_id="agentic-unit-run-0001", requested_workflow_ids=["WF-EVIDENCE-MATRIX"], as_of_date=None)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def state(self):  # type: ignore[no-untyped-def]
        run_id = self.service.repository.create_run(self.case_id, "a" * 64, self.service.config.budgets.as_dict())
        return self.service.orchestrator.agent_controller._state_view(
            run_id,
            self.case_id,
            self.request,
            {"phase": "RUN_START", "question_id": None, "workflow_ids": [], "required_gates": [], "required_edges": [], "missing_gates": [], "missing_edges": [], "blockers": []},
            [],
        )

    @staticmethod
    def proposal(state, *, action: AgentActionType = AgentActionType.CALL_TOOL, tool_id: str | None = "compile_legal_questions", arguments=None):  # type: ignore[no-untyped-def]
        return AgentStepProposal(
            proposal_id="proposal_unit_0001",
            run_id=state.run_id,
            case_id=state.case_id,
            state_version=state.state_version,
            action_type=action,
            tool_id=tool_id,
            arguments={} if arguments is None else arguments,
            expected_purpose="bounded test",
            required_preconditions=["CORE_VERIFIED", "CASE_EXISTS"],
            depends_on_step_ids=[],
            completion_claim="no legal completion is asserted",
            needs_user_input=False,
            user_question=None,
            blocker_code=None,
        )

    def test_strict_proposal_requires_all_fields_and_rejects_extra(self) -> None:
        payload = TestModelProvider().propose_step(
            {"STRUCTURED_RUN_STATE": {"run_id": "run_12345678", "case_id": "case_12345678", "state_version": 1, "user_intent": "x", "requested_workflow_ids": [], "active_workflow_ids": []}, "SAFE_TOOL_CATALOG": [{"tool_id": "compile_legal_questions"}]}
        )
        parsed = AgentStepProposal.model_validate(payload)
        self.assertEqual(parsed.action_type, AgentActionType.CALL_TOOL)
        payload["unexpected"] = True
        with self.assertRaises(Exception):
            AgentStepProposal.model_validate(payload)

    def test_catalog_is_filtered_and_has_required_metadata(self) -> None:
        state = self.state()
        visible = AgentToolCatalog().for_state(state)
        self.assertEqual([item["tool_id"] for item in visible], ["compile_legal_questions"])
        self.assertLess(len(visible), 58)
        required = {"tool_id", "purpose", "safe_user_facing_description", "input_schema", "read_write_class", "case_scope", "preconditions", "may_invalidate", "source_network_class", "human_approval_class", "current_enablement"}
        self.assertTrue(required.issubset(visible[0]))

    def test_unknown_tool_is_denied_by_independent_policy(self) -> None:
        state = self.state()
        proposal = self.proposal(state, tool_id="invent_tool")
        decision = self.service.orchestrator.agent_controller.policy.evaluate(proposal, state, self.request.actor, AgentRunBudget(self.service.config.budgets))
        self.assertEqual(decision.decision, PolicyDecision.DENY)
        self.assertEqual(decision.reason_code, "PLANNER_UNKNOWN_TOOL")

    def test_stale_state_forces_replan(self) -> None:
        state = self.state()
        self.service.repository.create_record(self.case_id, RecordType.FACT, {"synthetic": True}, {"source": "test"})
        proposal = self.proposal(
            state,
            arguments={"questions": [{"text": "x", "source_record_ids": []}], "origin": "test"},
        )
        decision = self.service.orchestrator.agent_controller.policy.evaluate(proposal, state, self.request.actor, AgentRunBudget(self.service.config.budgets))
        self.assertEqual(decision.decision, PolicyDecision.REPLAN)
        self.assertEqual(decision.reason_code, "PLANNER_STATE_STALE")

    def test_budget_counts_and_exhausts(self) -> None:
        budget = AgentRunBudget(RunBudgets(max_model_turns=1, max_approved_tool_calls=1))
        budget.consume_model_turn()
        with self.assertRaises(BudgetExceededError):
            budget.consume_model_turn()
        budget.may_approve_tool("compile_legal_questions")
        budget.note_approved_tool("compile_legal_questions")
        with self.assertRaises(BudgetExceededError):
            budget.may_approve_tool("compile_legal_questions")

    def test_no_gain_detects_identical_tool_loop(self) -> None:
        state = self.state()
        proposal = self.proposal(state, arguments={"questions": [{"text": "x", "source_record_ids": []}], "origin": "test"})
        policy = self.service.orchestrator.agent_controller.policy.evaluate(proposal, state, self.request.actor, AgentRunBudget(self.service.config.budgets))
        from iran_legal_agent.agentic import AgentStepResult
        result = AgentStepResult(proposal_id=proposal.proposal_id, action_type=proposal.action_type, tool_id=proposal.tool_id, status="PASS", state_version_before=state.state_version, state_version_after=state.state_version)
        detector = NoGainDetector()
        self.assertEqual(detector.observe(proposal, policy, result)[0], "SEMANTIC_NO_GAIN_LOOP")
        second = proposal.model_copy(update={"proposal_id": "proposal_unit_0002"})
        self.assertEqual(detector.observe(second, policy, result.model_copy(update={"proposal_id": second.proposal_id}))[0], "IDENTICAL_TOOL_LOOP")

    def test_false_completion_is_rejected(self) -> None:
        state = self.state().model_copy(update={"active_workflow_ids": ["WF-EVIDENCE-MATRIX"], "missing_gates": ["GATE-NEEDED"]})
        proposal = self.proposal(state, action=AgentActionType.COMPLETE, tool_id=None)
        decision = self.service.orchestrator.agent_controller.policy.evaluate(proposal, state, self.request.actor, AgentRunBudget(self.service.config.budgets))
        self.assertEqual(decision.reason_code, "PLANNER_FALSE_COMPLETION")

    def test_test_provider_is_not_actual_model(self) -> None:
        availability = TestModelProvider().availability()
        self.assertTrue(availability.available)
        self.assertFalse(availability.actual_model)

    def test_planner_state_version_advances_on_case_write(self) -> None:
        before = self.service.repository.planner_state_version(self.case_id)
        self.service.repository.create_record(self.case_id, RecordType.FACT, {"value": 1}, {"source": "test"})
        self.assertGreater(self.service.repository.planner_state_version(self.case_id), before)

    def test_required_agentic_failure_codes_are_declared(self) -> None:
        required = {"MODEL_UNAVAILABLE", "MODEL_TIMEOUT", "MODEL_RATE_LIMIT", "PLANNER_OUTPUT_INVALID", "PLANNER_UNKNOWN_TOOL", "PLANNER_ARGUMENT_INVALID", "PLANNER_STATE_STALE", "PLANNER_FALSE_COMPLETION", "POLICY_DENIED", "TOOL_TIMEOUT", "TOOL_ERROR", "TOOL_RESULT_INVALID", "STATE_CHANGED_BEFORE_EXECUTION", "NO_GAIN_LOOP", "BUDGET_EXHAUSTED", "SOURCE_DISABLED", "CITATOR_BLOCKED", "NEEDS_USER"}
        self.assertTrue(required.issubset(AGENTIC_FAILURE_CODES))
