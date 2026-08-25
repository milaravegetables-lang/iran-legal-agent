from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from iran_legal_agent.models import CaseCreateRequest, RunRequest
from iran_legal_agent.service import LegalAgentService

from tests.support import make_config


class ActualAcceptanceTests(unittest.TestCase):
    def test_actual_model_run_only_with_real_provider(self) -> None:
        model_id = os.getenv("IRAN_LEGAL_MODEL_ID")
        available = bool(os.getenv("OPENAI_API_KEY") and model_id and importlib.util.find_spec("openai"))
        if not available:
            self.skipTest("Actual-Agent Pending: real SDK, credential, and configured model are unavailable; no mock is counted.")
        with tempfile.TemporaryDirectory(prefix="actual-agent-") as directory:
            config = make_config(Path(directory))
            config = __import__("dataclasses").replace(config, model_provider="openai-responses", model_id=model_id)
            service = LegalAgentService(config)
            case = service.create_case(CaseCreateRequest(title="Sanitized actual-agent case", metadata={"synthetic": True}, provenance={"source": "actual-agent-sanitized-fixture"}, idempotency_key="actual-case-0001"))
            result = service.run(case["case_id"], RunRequest(task="Organize the synthetic case and list unresolved evidence questions without stating current law.", actor=service.local_actor(), request_id="actual-run-0001", requested_workflow_ids=["WF-EVIDENCE-MATRIX"], as_of_date=None))
            self.assertGreater(result["budget_usage"]["agent_turns"], 0)

    def test_human_gold_requires_qualified_human_evidence(self) -> None:
        if os.getenv("IRAN_LEGAL_QUALIFIED_HUMAN_GOLD") != "1":
            self.skipTest("Human Gold Pending: no qualified Human/domain approval evidence was supplied.")
        evidence_path = os.getenv("IRAN_LEGAL_HUMAN_GOLD_EVIDENCE")
        self.assertTrue(evidence_path and Path(evidence_path).is_file())

    def test_official_source_live_acceptance_requires_executed_evidence(self) -> None:
        if os.getenv("IRAN_LEGAL_OFFICIAL_SOURCE_LIVE_ACCEPTED") != "1":
            self.skipTest("Official Source Acceptance Pending: no executed verified-adapter evidence was supplied.")
        evidence_path = os.getenv("IRAN_LEGAL_OFFICIAL_SOURCE_EVIDENCE")
        self.assertTrue(evidence_path and Path(evidence_path).is_file())

    def test_chatgpt_live_acceptance_requires_target_workspace(self) -> None:
        if os.getenv("IRAN_LEGAL_CHATGPT_LIVE_ACCEPTED") != "1":
            self.skipTest("ChatGPT Live Pending: the target workspace was not connected and exercised.")
        evidence_path = os.getenv("IRAN_LEGAL_CHATGPT_LIVE_EVIDENCE")
        self.assertTrue(evidence_path and Path(evidence_path).is_file())
