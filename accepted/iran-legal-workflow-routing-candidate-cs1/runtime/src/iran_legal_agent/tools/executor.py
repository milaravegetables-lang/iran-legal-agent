"""Single fail-closed execution boundary for every custom tool."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from ..core_adapter import LegalCoreAdapter
from ..errors import AuthorizationError, BudgetExceededError, LegalAgentError, ValidationError
from ..guardrails import GuardrailEngine
from ..models import AuthorizationClass, ToolExecutionResult, ToolInvocation
from ..repository import CaseRepository, sha_json
from ..schema_validation import validate_json_schema
from .catalog import TOOL_CATALOG
from .handlers_case import CaseDocumentHandlers
from .handlers_draft import DraftDiagnosticHandlers
from .handlers_legal import LegalAnalysisHandlers


@dataclass(slots=True)
class ToolCallBudget:
    maximum: int
    used: int = 0

    def consume(self) -> None:
        if self.used >= self.maximum:
            raise BudgetExceededError("INCOMPLETE_BUDGET_EXHAUSTED", "maximum tool calls for this run were reached")
        self.used += 1


class GuardedToolExecutor:
    def __init__(
        self,
        repository: CaseRepository,
        core: LegalCoreAdapter,
        guardrails: GuardrailEngine,
        handler_groups: tuple[CaseDocumentHandlers, LegalAnalysisHandlers, DraftDiagnosticHandlers],
    ) -> None:
        self.repository = repository
        self.core = core
        self.guardrails = guardrails
        self.handler_groups = handler_groups
        coverage: set[str] = set()
        for group in handler_groups:
            overlap = coverage.intersection(group.TOOL_IDS)
            if overlap:
                raise RuntimeError(f"duplicate tool handlers: {sorted(overlap)}")
            coverage.update(group.TOOL_IDS)
        if coverage != set(TOOL_CATALOG):
            raise RuntimeError(
                f"tool handler/catalog mismatch; missing={sorted(set(TOOL_CATALOG)-coverage)}, extra={sorted(coverage-set(TOOL_CATALOG))}"
            )

    def _authorize(self, actual: AuthorizationClass, required: AuthorizationClass) -> None:
        allowed: dict[AuthorizationClass, set[AuthorizationClass]] = {
            AuthorizationClass.PUBLIC_READ: {AuthorizationClass.PUBLIC_READ},
            AuthorizationClass.CASE_READER: {AuthorizationClass.PUBLIC_READ, AuthorizationClass.CASE_READER},
            AuthorizationClass.CASE_EDITOR: {AuthorizationClass.PUBLIC_READ, AuthorizationClass.CASE_READER, AuthorizationClass.CASE_EDITOR},
            AuthorizationClass.LEGAL_OPERATOR: {
                AuthorizationClass.PUBLIC_READ,
                AuthorizationClass.CASE_READER,
                AuthorizationClass.CASE_EDITOR,
                AuthorizationClass.LEGAL_OPERATOR,
            },
            AuthorizationClass.HUMAN_REVIEWER: {
                AuthorizationClass.PUBLIC_READ,
                AuthorizationClass.CASE_READER,
                AuthorizationClass.HUMAN_REVIEWER,
            },
            AuthorizationClass.SYSTEM: {
                AuthorizationClass.PUBLIC_READ,
                AuthorizationClass.CASE_READER,
                AuthorizationClass.CASE_EDITOR,
                AuthorizationClass.LEGAL_OPERATOR,
                AuthorizationClass.SYSTEM,
            },
        }
        if required not in allowed[actual]:
            raise AuthorizationError("TOOL_UNAUTHORIZED", "actor lacks the tool's declared authorization class")

    def _handler(self, tool_id: str):  # type: ignore[no-untyped-def]
        for group in self.handler_groups:
            if tool_id in group.TOOL_IDS:
                return group
        raise ValidationError("TOOL_HANDLER_MISSING", "tool has no registered handler")

    def execute(self, invocation: ToolInvocation, budget: ToolCallBudget | None = None) -> ToolExecutionResult:
        started = time.monotonic()
        spec = TOOL_CATALOG.get(invocation.tool_id)
        if spec is None:
            return ToolExecutionResult(
                ok=False,
                tool_id=invocation.tool_id,
                case_id=invocation.case_id,
                error={"code": "TOOL_UNKNOWN", "message": "tool is not registered", "retryable": False},
            )
        try:
            if budget:
                budget.consume()
            self.core.load_core()
            validate_json_schema(invocation.arguments, spec.input_schema)
            self.guardrails.enforce_no_raw_path(invocation.arguments)
            self._authorize(invocation.actor.authorization_class, spec.authorization_class)
            if spec.case_scope != "GLOBAL_CREATE":
                self.repository.get_case(invocation.case_id)
            request_hash = sha_json(
                {
                    "tool_id": invocation.tool_id,
                    "case_id": invocation.case_id,
                    "actor_class": invocation.actor.authorization_class.value,
                    "arguments": invocation.arguments,
                }
            )
            scope = "global:create_case" if spec.case_scope == "GLOBAL_CREATE" else f"{invocation.case_id}:{invocation.tool_id}"
            if spec.idempotency == "REQUEST_ID_REQUIRED":
                cached = self.repository.get_idempotent(scope, invocation.request_id, request_hash)
                if cached is not None:
                    return ToolExecutionResult.model_validate(cached)
            result_payload = self._handler(invocation.tool_id).handle(
                invocation.tool_id,
                invocation.case_id,
                invocation.arguments,
                invocation.actor.authorization_class.value,
                invocation.run_id,
            )
            result_case_id = invocation.case_id
            if invocation.tool_id == "create_case":
                result_case_id = result_payload["case"]["case_id"]
            elapsed_ms = int((time.monotonic() - started) * 1000)
            warnings: list[str] = []
            if elapsed_ms > spec.timeout_seconds * 1000:
                warnings.append("Tool exceeded its declared wall-clock budget after a locally completed operation; inspect diagnostics before reuse.")
            audit_id = self.repository.record_audit(
                case_id=result_case_id,
                run_id=invocation.run_id,
                actor_class=invocation.actor.authorization_class.value,
                event_type=spec.audit_event,
                subject_id=invocation.tool_id,
                details={
                    "status": "PASS",
                    "arguments_sha256": request_hash,
                    "result_sha256": sha_json(result_payload),
                    "elapsed_ms": elapsed_ms,
                    "external_action": False,
                },
            )
            result = ToolExecutionResult(
                ok=True,
                tool_id=invocation.tool_id,
                case_id=result_case_id,
                result=result_payload,
                warnings=warnings,
                audit_event_id=audit_id,
            )
            validate_json_schema(result.model_dump(mode="json"), spec.output_schema)
            if spec.idempotency == "REQUEST_ID_REQUIRED":
                self.repository.put_idempotent(scope, invocation.request_id, request_hash, result.model_dump(mode="json"))
            return result
        except LegalAgentError as exc:
            audit_id = self.repository.record_audit(
                case_id=None if spec.case_scope == "GLOBAL_CREATE" else invocation.case_id,
                run_id=invocation.run_id,
                actor_class=invocation.actor.authorization_class.value,
                event_type=spec.audit_event,
                subject_id=invocation.tool_id,
                details={
                    "status": "FAIL_CLOSED",
                    "error_code": exc.code,
                    "elapsed_ms": int((time.monotonic() - started) * 1000),
                    "external_action": False,
                },
            )
            return ToolExecutionResult(
                ok=False,
                tool_id=invocation.tool_id,
                case_id=invocation.case_id,
                error=exc.safe_dict(),
                audit_event_id=audit_id,
            )
        except Exception:
            audit_id = self.repository.record_audit(
                case_id=None if spec.case_scope == "GLOBAL_CREATE" else invocation.case_id,
                run_id=invocation.run_id,
                actor_class=invocation.actor.authorization_class.value,
                event_type=spec.audit_event,
                subject_id=invocation.tool_id,
                details={
                    "status": "FAIL_CLOSED",
                    "error_code": "TOOL_FAILED_CLOSED",
                    "elapsed_ms": int((time.monotonic() - started) * 1000),
                    "external_action": False,
                },
            )
            return ToolExecutionResult(
                ok=False,
                tool_id=invocation.tool_id,
                case_id=invocation.case_id,
                error={"code": "TOOL_FAILED_CLOSED", "message": "tool failed closed; inspect the incident trace", "retryable": False},
                audit_event_id=audit_id,
            )
