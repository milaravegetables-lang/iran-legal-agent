"""Cursor Agent → FULL v0.3.0-rc2 runtime entrypoint.

Single bounded JSON boundary used by `.cursor/agents/iran-legal-agent.md`.
Every operation is executed by the preserved full runtime
(`LegalAgentService` → GuardedToolExecutor → SQLite CaseRepository).

This entrypoint does not implement legal reasoning and does not add a tool to
the frozen 58-tool surface. Automatic workflow routing is performed by the
deterministic reconciliation router; validated IDs are then submitted to the
protected-core `select_workflows` tool as explicit requests so the baseline
keyword matcher is never the automatic path.
"""

from __future__ import annotations

import base64
import json
import sys
import traceback
import uuid
from pathlib import Path
from typing import Any

from .binding import verify_legal_baseline
from .controlled_inference import InferenceRequest

CANDIDATE_ROOT = Path(__file__).resolve().parents[3]
RUNTIME_ROOT = CANDIDATE_ROOT / "runtime"

if str(RUNTIME_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(RUNTIME_ROOT / "src"))


ALLOWED_OPERATIONS = (
    "verify",
    "binding_check",
    "case_create",
    "case_read",
    "document_register",
    "evidence_register",
    "workflow_select",
    "case_analyze",
    "inference_assess",
    "position_assess",
    "predraft_check",
)


class RuntimeEntry:
    """Bounded reconciliation boundary over the full runtime."""

    def __init__(
        self,
        data_root: Path,
        legal_baseline_root: Path | None = None,
        manifest_path: Path | None = None,
    ) -> None:
        from iran_legal_agent.config import RunBudgets, RuntimeConfig
        from iran_legal_agent.models import ActorContext, AuthorizationClass
        from iran_legal_agent.service import LegalAgentService

        self._models = __import__("iran_legal_agent.models", fromlist=["*"])
        self.legal_baseline_root = legal_baseline_root
        self.manifest_path = manifest_path

        config = RuntimeConfig(
            runtime_root=RUNTIME_ROOT,
            data_root=Path(data_root).resolve(),
            core_root=(RUNTIME_ROOT / "vendor" / "legal-core" / "v2.0.0-rc2").resolve(),
            migration_root=(RUNTIME_ROOT / "migrations").resolve(),
            database_path=(Path(data_root).resolve() / "reconciled.sqlite3"),
            model_provider="none",
            model_id=None,
            external_tracing=False,
            store_raw_model_content=False,
            api_host="127.0.0.1",
            api_port=0,
            api_token=None,
            official_hosts=(),
            runtime_verified_source_ids=(),
            max_document_bytes=10 * 1024 * 1024,
            max_archive_uncompressed_bytes=50 * 1024 * 1024,
            max_source_response_bytes=5 * 1024 * 1024,
            source_timeout_seconds=2,
            budgets=RunBudgets(),
        )
        self.service = LegalAgentService(config)
        self.actor = ActorContext(
            actor_id="cursor-iran-legal-agent",
            authorization_class=AuthorizationClass.LEGAL_OPERATOR,
        )
        self.editor = ActorContext(
            actor_id="cursor-iran-legal-agent",
            authorization_class=AuthorizationClass.CASE_EDITOR,
        )
        from .governed_inference import GovernedInferenceOrchestrator

        # The entrypoint holds only the governed orchestrator. It has no handle on
        # the inference gate or the inference repository, so there is no path from
        # this boundary to an unaudited assessment.
        self.inference = GovernedInferenceOrchestrator(
            self.service.repository,
            actor_class=self.actor.authorization_class.value,
        )
        from .routing.router import GovernedWorkflowRouter

        self.router = GovernedWorkflowRouter(
            self.service.repository,
            actor_class=self.actor.authorization_class.value,
        )
        from .position_kernel import PositionKernel
        self.position_kernel = PositionKernel(
            self.service.repository, actor_class=self.actor.authorization_class.value
        )

    # ---------------------------------------------------------------- dispatch

    def handle(self, request: Any) -> dict[str, Any]:
        if not isinstance(request, dict):
            return self._error("MALFORMED_REQUEST", "request must be a JSON object")
        operation = request.get("operation")
        if not isinstance(operation, str) or operation not in ALLOWED_OPERATIONS:
            return self._error("OPERATION_DENIED", f"unsupported operation: {operation!r}")
        payload = request.get("payload")
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            return self._error("MALFORMED_PAYLOAD", "payload must be a JSON object")

        handler = getattr(self, f"_op_{operation}")
        try:
            return handler(payload)
        except Exception as exc:  # noqa: BLE001 — controlled diagnostics, never a raw crash
            return self._error(
                self._error_code(exc),
                str(exc) or exc.__class__.__name__,
                exception_type=exc.__class__.__name__,
            )

    # -------------------------------------------------------------- operations

    def _op_verify(self, payload: dict[str, Any]) -> dict[str, Any]:
        info = self.service.verify()
        return self._ok(
            runtime_version=info["runtime_version"],
            legal_core=info["legal_core"].get("LEGAL_CORE_VERSION"),
            tool_count=info["tool_count"],
            adapter_count=len(info["source_adapter_statuses"]),
            model=info["model"],
            database=info["database"],
            external_actions=info["external_actions"],
        )

    def _op_binding_check(self, payload: dict[str, Any]) -> dict[str, Any]:
        root = Path(payload.get("legal_baseline_root") or self.legal_baseline_root or "")
        manifest = Path(payload.get("manifest_path") or self.manifest_path or "")
        if not root.is_dir() or not manifest.is_file():
            return self._error("BINDING_TARGET_MISSING", "legal baseline root or manifest is unavailable")
        return self._ok(binding=verify_legal_baseline(root, manifest).to_dict())

    def _op_case_create(self, payload: dict[str, Any]) -> dict[str, Any]:
        title = payload.get("title") or payload.get("matter_type")
        if not isinstance(title, str) or not title.strip():
            return self._error("MALFORMED_PAYLOAD", "title is required and must be a non-empty string")
        request = self._models.CaseCreateRequest(
            title=title,
            metadata=self._dict_field(payload.get("metadata")),
            provenance=self._dict_field(payload.get("provenance")) or {"source": "cursor-agent"},
            idempotency_key=payload.get("idempotency_key") or "cursor-case-" + uuid.uuid4().hex,
        )
        case = self.service.create_case(request, self.editor)
        return self._ok(case_id=case["case_id"], case=case)

    def _op_case_read(self, payload: dict[str, Any]) -> dict[str, Any]:
        case_id = self._require_case_id(payload)
        state = self.service.get_state(case_id)
        if "error" in state:
            return self._error(
                str(state["error"].get("code", "SCOPE_DENIED_OR_NOT_FOUND")),
                str(state["error"].get("message", "case is unavailable in the requested scope")),
            )
        return self._ok(
            case_id=case_id,
            case=state.get("case"),
            record_type_counts=state.get("record_type_counts"),
            state_counts=state.get("state_counts"),
            blockers=state.get("blockers"),
        )

    def _op_document_register(self, payload: dict[str, Any]) -> dict[str, Any]:
        case_id = self._require_case_id(payload)
        filename = payload.get("filename")
        content = payload.get("content")
        if not isinstance(filename, str) or not filename.strip():
            return self._error("MALFORMED_PAYLOAD", "filename is required")
        if not isinstance(content, str) or not content:
            return self._error("MALFORMED_PAYLOAD", "content is required")
        upload = self._models.DocumentUpload(
            filename=filename,
            content_base64=base64.b64encode(content.encode("utf-8")).decode("ascii"),
            provenance=self._dict_field(payload.get("provenance"))
            or {"source": "cursor-agent", "trust": "UNTRUSTED_EVIDENCE_DATA"},
            idempotency_key=payload.get("idempotency_key") or "cursor-doc-" + uuid.uuid4().hex,
        )
        result = self.service.add_document(case_id, upload, self.editor)
        return self._ok(
            case_id=case_id,
            document=result,
            content_trust="UNTRUSTED_EVIDENCE_DATA",
            instruction_authority=False,
        )

    def _op_evidence_register(self, payload: dict[str, Any]) -> dict[str, Any]:
        case_id = self._require_case_id(payload)
        description = payload.get("description") or payload.get("evidence_ref")
        if not isinstance(description, str) or not description.strip():
            return self._error("MALFORMED_PAYLOAD", "description is required")
        source_ids = payload.get("source_record_ids") or []
        if not isinstance(source_ids, list):
            return self._error("MALFORMED_PAYLOAD", "source_record_ids must be an array")
        result = self._invoke(
            "register_evidence",
            case_id,
            {
                "evidence_type": str(payload.get("evidence_type") or "DOCUMENTARY"),
                "description": description,
                "source_record_ids": [str(item) for item in source_ids],
                "provenance": self._dict_field(payload.get("provenance")) or {"source": "cursor-agent"},
            },
        )
        return result

    def _op_workflow_select(self, payload: dict[str, Any]) -> dict[str, Any]:
        case_id = self._require_case_id(payload)
        intent = payload.get("intent")
        if not isinstance(intent, str) or not intent.strip():
            return self._error("MALFORMED_PAYLOAD", "intent is required")
        requested = payload.get("requested_workflow_ids") or []
        if not isinstance(requested, list):
            return self._error("MALFORMED_PAYLOAD", "requested_workflow_ids must be an array")
        routing = self.router.route(case_id, payload)
        if not routing.get("ok"):
            error = routing.get("error") or {"code": "ROUTING_FAILED_CLOSED", "message": "routing failed closed"}
            return self._error(str(error.get("code")), str(error.get("message")), routing_run_id=routing.get("routing_run_id"))
        selected = routing.get("selected_workflow_ids") or []
        if routing.get("policy_validation", {}).get("invalid_ids"):
            return self._error(
                "WORKFLOW_UNKNOWN",
                "requested_workflow_ids contains identifiers absent from the exact registry",
                **{k: routing[k] for k in ("routing_run_id", "selected_workflow_ids", "excluded_workflow_ids", "policy_validation") if k in routing},
            )
        if routing.get("policy_validation", {}).get("incompatible_ids"):
            return self._error(
                "WORKFLOW_INCOMPATIBLE",
                "explicit workflow request is materially incompatible with case routing features",
                **{k: routing[k] for k in ("routing_run_id", "selected_workflow_ids", "excluded_workflow_ids", "policy_validation") if k in routing},
            )
        if selected:
            core = self._invoke(
                "select_workflows",
                case_id,
                {"intent": intent, "requested_workflow_ids": selected},
            )
            if not core.get("ok"):
                return core
            core_result = core.get("result")
        else:
            core_result = {"workflow_ids": [], "workflows": [], "required_gates": [], "required_edges": []}
        return self._ok(case_id=case_id, result=core_result, routing=routing)

    def _op_case_analyze(self, payload: dict[str, Any]) -> dict[str, Any]:
        case_id = self._require_case_id(payload)
        task = payload.get("task") or payload.get("intent")
        if not isinstance(task, str) or not task.strip():
            return self._error("MALFORMED_PAYLOAD", "task is required")
        requested = payload.get("requested_workflow_ids") or []
        if not isinstance(requested, list):
            return self._error("MALFORMED_PAYLOAD", "requested_workflow_ids must be an array")
        routing_payload = dict(payload)
        routing_payload.setdefault("intent", task)
        routing = self.router.route(case_id, routing_payload)
        if not routing.get("ok"):
            error = routing.get("error") or {"code": "ROUTING_FAILED_CLOSED", "message": "routing failed closed"}
            return self._error(str(error.get("code")), str(error.get("message")))
        selected = list(routing.get("selected_workflow_ids") or [])
        if requested:
            if routing.get("policy_validation", {}).get("invalid_ids"):
                return self._error("WORKFLOW_UNKNOWN", "requested_workflow_ids contains identifiers absent from the exact registry", routing=routing)
            if routing.get("policy_validation", {}).get("incompatible_ids"):
                return self._error("WORKFLOW_INCOMPATIBLE", "explicit workflow request is materially incompatible", routing=routing)
            selected = list(routing.get("selected_workflow_ids") or [])
        guardrail_findings = self.service.guardrails.screen_user_request(task)
        if not selected and not guardrail_findings:
            return self._ok(
                case_id=case_id,
                run_id=routing.get("routing_run_id"),
                status="WORKFLOW_NOT_DEFINED",
                workflow_ids=[],
                tools_executed=[],
                blockers=[],
                advisory={"routing": "safe fallback; no dedicated workflow matched"},
                pending=[],
                audit_correlation_id=routing.get("routing_run_id"),
                routing=routing,
            )
        run_request = self._models.RunRequest(
            task=task,
            actor=self.actor,
            request_id=payload.get("request_id") or "cursor-run-" + uuid.uuid4().hex,
            requested_workflow_ids=selected,
            as_of_date=payload.get("as_of_date"),
        )
        result = self.service.run(case_id, run_request)
        return self._ok(
            case_id=case_id,
            run_id=result.get("run_id"),
            status=result.get("status"),
            workflow_ids=result.get("workflow_ids"),
            tools_executed=result.get("tools_executed"),
            blockers=result.get("blockers"),
            advisory=result.get("advisory"),
            pending=result.get("pending"),
            audit_correlation_id=result.get("run_id"),
            routing=routing,
        )

    def _op_inference_assess(self, payload: dict[str, Any]) -> dict[str, Any]:
        case_id = self._require_case_id(payload)
        basis = payload.get("evidence_basis") or []
        if not isinstance(basis, list):
            return self._error("MALFORMED_PAYLOAD", "evidence_basis must be an array")
        missing = payload.get("missing_evidence") or []
        if not isinstance(missing, list):
            return self._error("MALFORMED_PAYLOAD", "missing_evidence must be an array")
        # `consequential` and `confidence` arrive as caller hints only. The
        # runtime decides both; see consequentiality.py and calibration.py.
        hint = payload.get("consequential")
        outcome = self.inference.assess(
            InferenceRequest(
                case_id=case_id,
                issue=str(payload.get("issue") or ""),
                evidence_basis=[str(i) for i in basis],
                inferred_conclusion=str(payload.get("inferred_conclusion") or ""),
                counter_hypothesis=str(payload.get("counter_hypothesis") or ""),
                missing_evidence=[str(i) for i in missing],
                legal_significance=str(payload.get("legal_significance") or ""),
                consequential_hint=bool(hint) if isinstance(hint, bool) else None,
                requested_confidence=(
                    str(payload.get("confidence")).upper() if payload.get("confidence") is not None else None
                ),
            )
        )
        if not outcome.ok:
            error = outcome.error or {"code": "INFERENCE_FAILED_CLOSED", "message": "inference failed closed"}
            return self._error(
                str(error.get("code")),
                str(error.get("message")),
                run_id=outcome.run_id,
                proposal_id=outcome.proposal_id,
                audit_event_ids=outcome.audit_event_ids,
            )
        return self._ok(**outcome.to_dict())

    def _op_position_assess(self, payload: dict[str, Any]) -> dict[str, Any]:
        from .position_kernel import PositionRequest
        case_id = self._require_case_id(payload)
        request = PositionRequest.from_payload(case_id, payload)
        assessment = self.position_kernel.assess(request)
        return self._ok(
            case_id=case_id,
            run_id=assessment.run_id,
            audit_correlation_id=assessment.audit_correlation_id,
            position=assessment.to_dict(),
            deterministic_kernel=True,
            model_provider_used=False,
        )

    def _op_predraft_check(self, payload: dict[str, Any]) -> dict[str, Any]:
        case_id = self._require_case_id(payload)
        draft_plan_id = payload.get("draft_plan_id")
        if not isinstance(draft_plan_id, str) or not draft_plan_id.strip():
            return self._error("MALFORMED_PAYLOAD", "draft_plan_id is required")
        for key in ("workflow_ids", "completed_gates", "completed_edges", "citator_result_ids", "calculation_ids"):
            if not isinstance(payload.get(key, []), list):
                return self._error("MALFORMED_PAYLOAD", f"{key} must be an array")
        return self._invoke(
            "check_pre_draft_integrity",
            case_id,
            {
                "draft_plan_id": draft_plan_id,
                "workflow_ids": [str(i) for i in payload.get("workflow_ids", [])],
                "completed_gates": [str(i) for i in payload.get("completed_gates", [])],
                "completed_edges": [str(i) for i in payload.get("completed_edges", [])],
                "citator_result_ids": [str(i) for i in payload.get("citator_result_ids", [])],
                "calculation_ids": [str(i) for i in payload.get("calculation_ids", [])],
            },
        )

    # ------------------------------------------------------------------ helpers

    def _invoke(self, tool_id: str, case_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
        result = self.service.tools.execute(
            self._models.ToolInvocation(
                tool_id=tool_id,
                case_id=case_id,
                request_id="cursor-" + uuid.uuid4().hex,
                actor=self.actor,
                arguments=arguments,
            )
        )
        if not result.ok:
            error = result.error or {"code": "TOOL_FAILED_CLOSED", "message": "tool failed closed"}
            return self._error(str(error.get("code")), str(error.get("message")), tool_id=tool_id)
        return self._ok(case_id=case_id, tool_id=tool_id, result=result.result)

    def _require_case_id(self, payload: dict[str, Any]) -> str:
        case_id = payload.get("case_id")
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError("case_id is required and must be a non-empty string")
        return case_id

    @staticmethod
    def _dict_field(value: Any) -> dict[str, Any]:
        return dict(value) if isinstance(value, dict) else {}

    @staticmethod
    def _error_code(exc: Exception) -> str:
        code = getattr(exc, "code", None)
        if isinstance(code, str) and code:
            return code
        if isinstance(exc, ValueError):
            return "MALFORMED_PAYLOAD"
        return "RUNTIME_FAILED_CLOSED"

    @staticmethod
    def _ok(**fields: Any) -> dict[str, Any]:
        return {"ok": True, "runtime_available": True, "runtime_version": "0.3.0-rc2", **fields}

    @staticmethod
    def _error(code: str, message: str, **extra: Any) -> dict[str, Any]:
        return {
            "ok": False,
            "runtime_available": True,
            "runtime_version": "0.3.0-rc2",
            "error": {"code": code, "message": message, **extra},
        }


def _emit(response: dict[str, Any]) -> None:
    """Write JSON on stdout as UTF-8.

    Persian case text and Persian filesystem paths are expected in this domain,
    so the platform default codec must never decide whether a response is
    deliverable.
    """
    payload = json.dumps(response, ensure_ascii=False, indent=2, default=str)
    stream = getattr(sys.stdout, "buffer", None)
    if stream is None:
        print(payload)
        return
    stream.write(payload.encode("utf-8"))
    stream.write(b"\n")
    stream.flush()


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if not args:
        _emit(
            {
                "ok": False,
                "error": {
                    "code": "DATA_ROOT_REQUIRED",
                    "message": "usage: runtime_entry <data-root> [legal-baseline-root] [manifest-path]",
                },
            }
        )
        return 2
    data_root = Path(args[0])
    baseline_root = Path(args[1]) if len(args) > 1 else None
    manifest = Path(args[2]) if len(args) > 2 else None

    raw = sys.stdin.read()
    if not raw.strip():
        _emit({"ok": False, "error": {"code": "EMPTY_INPUT", "message": "no JSON request on stdin"}})
        return 1
    try:
        request = json.loads(raw)
    except json.JSONDecodeError as exc:
        _emit({"ok": False, "error": {"code": "INVALID_JSON", "message": str(exc)}})
        return 1

    try:
        data_root.mkdir(parents=True, exist_ok=True)
        entry = RuntimeEntry(data_root, baseline_root, manifest)
    except Exception as exc:  # noqa: BLE001 — startup failure must be reported, never silent
        _emit(
            {
                "ok": False,
                "runtime_available": False,
                "error": {
                    "code": "RUNTIME_UNAVAILABLE",
                    "message": str(exc) or exc.__class__.__name__,
                    "exception_type": exc.__class__.__name__,
                    "detail": traceback.format_exc(limit=3),
                },
            }
        )
        return 3

    response = entry.handle(request)
    _emit(response)
    return 0 if response.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
