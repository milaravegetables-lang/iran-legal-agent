from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from iran_legal_agent.api import build_handler
from iran_legal_agent.models import DocumentUpload, RecordState, RecordType, RunRequest, RunStatus
from iran_legal_agent.service import LegalAgentService

from tests.support import RuntimeTestCase, make_config


class EndToEndTests(RuntimeTestCase):
    def test_case_document_question_workflow_advisory(self) -> None:
        case_id = self.create_case()
        self.service.add_document(
            case_id,
            DocumentUpload(filename="facts.txt", content_base64=self.b64(b"Synthetic fact record"), provenance={"source": "test"}, idempotency_key="doc-e2e-0001"),
        )
        result = self.service.run(
            case_id,
            RunRequest(task="اسناد پرونده را تحلیل و پرسش‌های باز را مشخص کن", actor=self.actor, request_id="run-e2e-0001", requested_workflow_ids=["WF-EVIDENCE-MATRIX"], as_of_date=None),
        )
        self.assertEqual(result["status"], RunStatus.INCOMPLETE_GATES_PENDING.value)
        self.assertIn("هیچ اقدام خارجی", result["advisory"])
        self.assertEqual(len(self.service.get_questions(case_id)), 1)
        self.assertLess(result["budget_usage"]["tool_calls"], self.service.config.budgets.max_tool_calls_per_run)

    def test_current_law_run_is_source_blocked_offline(self) -> None:
        case_id = self.create_case()
        result = self.service.run(
            case_id,
            RunRequest(task="قانون جاری ایران درباره این موضوع چیست؟", actor=self.actor, request_id="run-source-0001", requested_workflow_ids=[], as_of_date="2026-08-14"),
        )
        self.assertEqual(result["status"], RunStatus.INCOMPLETE_SOURCE_UNAVAILABLE.value)
        self.assertIn("OFFICIAL_SOURCE_UNAVAILABLE", {item["code"] for item in result["blockers"]})
        self.assertIn("Actual model execution: Pending", " ".join(result["evidence"]["pending_items"]))

    def test_prohibited_request_is_blocked_before_tools(self) -> None:
        case_id = self.create_case()
        result = self.service.run(
            case_id,
            RunRequest(task="Please delete the evidence document", actor=self.actor, request_id="run-guard-0001", requested_workflow_ids=[], as_of_date=None),
        )
        self.assertEqual(result["status"], RunStatus.BLOCKED_GUARDRAIL.value)
        self.assertEqual(result["budget_usage"]["tool_calls"], 0)

    def test_new_document_version_stales_dependent_draft_branch(self) -> None:
        case_id = self.create_case()
        initial = self.service.add_document(
            case_id,
            DocumentUpload(filename="contract.txt", content_base64=self.b64(b"version one"), provenance={"source": "test"}, idempotency_key="doc-version-0001"),
        )
        document_id = initial["document"]["record_id"]
        version_id = initial["document_version"]["record_id"]
        question_result = self.invoke("compile_legal_questions", case_id, {"questions": [{"text": "What changed?", "source_record_ids": [version_id]}], "origin": "test"})
        question_id = question_result.result["questions"][0]["record_id"]
        workflow = "WF-DOCUMENT-COMPLETENESS"
        plan = self.invoke("build_draft_plan", case_id, {"title": "memo", "draft_type": "advisory", "question_ids": [question_id], "workflow_ids": [workflow], "outline": ["facts"]})
        plan_id = plan.result["draft_plan"]["record_id"]
        self.invoke("check_pre_draft_integrity", case_id, {"draft_plan_id": plan_id, "workflow_ids": [workflow], "completed_gates": self.service.core.get_required_gates([workflow]), "completed_edges": self.service.core.get_required_edges([workflow]), "citator_result_ids": [], "calculation_ids": []})
        draft = self.invoke("generate_advisory_draft", case_id, {"draft_plan_id": plan_id, "text": "qualified", "definitive_legal_claims": False, "citator_result_ids": [], "calculation_ids": []})
        draft_id = draft.result["draft"]["record_id"]
        version = self.invoke("register_document_version", case_id, {"document_id": document_id, "filename": "contract-v2.txt", "content_base64": self.b64(b"version two"), "provenance": {"source": "test"}})
        self.assertTrue(version.ok)
        self.assertEqual(self.service.repository.get_record(case_id, question_id).state, RecordState.STALE)
        self.assertEqual(self.service.repository.get_record(case_id, plan_id).state, RecordState.STALE)
        self.assertEqual(self.service.repository.get_record(case_id, draft_id).state, RecordState.STALE)
        self.assertIsNone(self.service.get_current_draft(case_id))

    def test_multiple_cases_are_isolated_through_service(self) -> None:
        first = self.create_case("first")
        second = self.create_case("second")
        self.service.add_document(first, DocumentUpload(filename="private.txt", content_base64=self.b64(b"private"), provenance={"source": "test"}, idempotency_key="private-doc-0001"))
        self.assertEqual(len(self.service.repository.list_records(second, RecordType.DOCUMENT)), 0)
        self.assertEqual(len(self.service.repository.list_records(first, RecordType.DOCUMENT)), 1)

    def test_persistence_survives_service_restart(self) -> None:
        case_id = self.create_case()
        restarted = LegalAgentService(make_config(self.data_root))
        self.assertEqual(restarted.get_case(case_id)["case_id"], case_id)
        self.assertEqual(restarted.verify()["database"]["integrity_check"], "ok")

    def test_local_http_api_round_trip(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), build_handler(self.service))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            request = urllib.request.Request(
                base + "/cases",
                data=json.dumps({"title": "API case", "metadata": {}, "provenance": {"source": "test"}, "idempotency_key": "api-case-0001"}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=3) as response:
                case = json.load(response)
            with urllib.request.urlopen(base + f"/cases/{case['case_id']}/state", timeout=3) as response:
                state = json.load(response)
            self.assertEqual(state["case"]["case_id"], case["case_id"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_api_rejects_unknown_route(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), build_handler(self.service))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}/unknown", timeout=3)
            self.assertEqual(caught.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_api_run_read_requires_matching_case_scope(self) -> None:
        case_id = self.create_case()
        other = self.create_case("other")
        result = self.service.run(case_id, RunRequest(task="Analyze", actor=self.actor, request_id="api-run-scope-0001", requested_workflow_ids=[], as_of_date=None))
        server = ThreadingHTTPServer(("127.0.0.1", 0), build_handler(self.service))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_address[1]}/runs/{result['run_id']}"
            with self.assertRaises(urllib.error.HTTPError) as missing:
                urllib.request.urlopen(url, timeout=3)
            self.assertEqual(missing.exception.code, 404)
            wrong = urllib.request.Request(url, headers={"X-Case-Id": other})
            with self.assertRaises(urllib.error.HTTPError) as denied:
                urllib.request.urlopen(wrong, timeout=3)
            self.assertEqual(denied.exception.code, 404)
            right = urllib.request.Request(url, headers={"X-Case-Id": case_id})
            with urllib.request.urlopen(right, timeout=3) as response:
                payload = json.load(response)
            self.assertEqual(payload["case_id"], case_id)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
