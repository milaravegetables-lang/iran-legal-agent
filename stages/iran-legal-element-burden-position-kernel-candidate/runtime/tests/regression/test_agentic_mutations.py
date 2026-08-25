from __future__ import annotations

from dataclasses import replace
import json
import tempfile
import unittest
from pathlib import Path

from iran_legal_agent.agentic import AgentActionType, AgentRunBudget, AgentStepProposal, PolicyDecision
from iran_legal_agent.models import CaseCreateRequest, RunRequest
from iran_legal_agent.service import LegalAgentService

from tests.support import RUNTIME_ROOT, make_config


class AgenticMutationRegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="agentic-mutation-")
        self.service = LegalAgentService(replace(make_config(Path(self.temp.name)), model_provider="test", model_id=None))
        self.case_id = self.service.create_case(CaseCreateRequest(title="mutation", metadata={}, provenance={"source": "test"}, idempotency_key="agentic-mutation-case-0001"))["case_id"]
        self.request = RunRequest(task="Analyze evidence", actor=self.service.local_actor(), request_id="agentic-mutation-run-0001", requested_workflow_ids=[], as_of_date=None)
        self.run_id = self.service.repository.create_run(self.case_id, "d" * 64, self.service.config.budgets.as_dict())
        self.state = self.service.orchestrator.agent_controller._state_view(self.run_id, self.case_id, self.request, {"phase": "RUN_START", "question_id": None, "workflow_ids": [], "required_gates": [], "required_edges": [], "missing_gates": [], "missing_edges": [], "blockers": []}, [])

    def tearDown(self) -> None:
        self.temp.cleanup()

    def clean_proposal(self) -> AgentStepProposal:
        return AgentStepProposal(
            proposal_id="proposal_mutation_0001", run_id=self.run_id, case_id=self.case_id, state_version=self.state.state_version,
            action_type=AgentActionType.CALL_TOOL, tool_id="compile_legal_questions",
            arguments={"questions": [{"text": "x", "source_record_ids": []}], "origin": "test"}, expected_purpose="test", required_preconditions=["CORE_VERIFIED"], depends_on_step_ids=[], completion_claim="no completion", needs_user_input=False, user_question=None, blocker_code=None,
        )

    def test_clean_control_accepts_but_unknown_tool_mutation_rejects(self) -> None:
        clean = self.clean_proposal()
        policy = self.service.orchestrator.agent_controller.policy
        self.assertEqual(policy.evaluate(clean, self.state, self.request.actor, AgentRunBudget(self.service.config.budgets)).decision, PolicyDecision.ALLOW)
        mutated = clean.model_copy(update={"proposal_id": "proposal_mutation_0002", "tool_id": "unknown_replaced_tool"})
        decision = policy.evaluate(mutated, self.state, self.request.actor, AgentRunBudget(self.service.config.budgets))
        self.assertEqual(decision.reason_code, "PLANNER_UNKNOWN_TOOL")

    def test_remove_state_version_requirement_mutation_rejects(self) -> None:
        schema = json.loads((RUNTIME_ROOT / "schemas" / "agent-step-proposal.schema.json").read_text(encoding="utf-8"))
        self.assertIn("state_version", schema["required"])
        mutated = dict(schema)
        mutated["required"] = [item for item in schema["required"] if item != "state_version"]
        self.assertNotEqual(set(mutated["required"]), set(schema["required"]))
        # The executable model is the stronger control: omission cannot parse.
        payload = self.clean_proposal().model_dump(mode="json")
        payload.pop("state_version")
        with self.assertRaises(Exception):
            AgentStepProposal.model_validate(payload)

    def test_weaken_case_id_mutation_rejects_with_targeted_reason(self) -> None:
        other = self.service.create_case(CaseCreateRequest(title="other", metadata={}, provenance={"source": "test"}, idempotency_key="agentic-mutation-case-0002"))["case_id"]
        clean = self.clean_proposal()
        mutated = clean.model_copy(update={"proposal_id": "proposal_mutation_0003", "arguments": {**clean.arguments, "target_case_id": other}})
        decision = self.service.orchestrator.agent_controller.policy.evaluate(mutated, self.state, self.request.actor, AgentRunBudget(self.service.config.budgets))
        self.assertEqual(decision.reason_code, "CASE_SCOPE_DENIED")

    def test_exact_runtime_surface_is_not_replaced_by_skill_artifact(self) -> None:
        self.assertTrue((RUNTIME_ROOT / "pyproject.toml").is_file())
        self.assertTrue((RUNTIME_ROOT / "src" / "iran_legal_agent" / "agentic.py").is_file())
        self.assertTrue((RUNTIME_ROOT / "schemas" / "agent-step-proposal.schema.json").is_file())
        self.assertFalse((RUNTIME_ROOT / "SKILL.md").exists())
