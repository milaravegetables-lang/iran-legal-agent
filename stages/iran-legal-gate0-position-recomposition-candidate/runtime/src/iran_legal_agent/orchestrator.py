"""Finite manager-style orchestrator with deterministic authority and termination."""
from __future__ import annotations

import hashlib
import time
from typing import Any

from .agentic import AgentPlanner, AgentRunController
from .citator import AFFIRMATIVE_STATES, CitatorEngine
from .config import RunBudgets
from .core_adapter import LegalCoreAdapter
from .errors import BudgetExceededError, LegalAgentError
from .guardrails import GuardrailEngine
from .model_provider import ModelProvider
from .models import (
    ActorContext,
    AuditEvidence,
    AuthorizationClass,
    Blocker,
    CitatorState,
    RecordState,
    RecordType,
    RunRequest,
    RunResult,
    RunStatus,
    ToolInvocation,
)
from .repository import CaseRepository, now_iso
from .tools.executor import GuardedToolExecutor, ToolCallBudget


class RunBudget:
    def __init__(self, limits: RunBudgets) -> None:
        self.limits = limits
        self.started = time.monotonic()
        self.agent_turns = 0
        self.research_rounds = 0
        self.specialist_calls = 0
        self.no_gain_steps = 0

    def check_time(self) -> None:
        if time.monotonic() - self.started > self.limits.run_timeout_seconds:
            raise BudgetExceededError("INCOMPLETE_BUDGET_EXHAUSTED", "run timeout was reached")

    def model_turn(self) -> None:
        self.check_time()
        if self.agent_turns >= self.limits.max_agent_turns:
            raise BudgetExceededError("INCOMPLETE_BUDGET_EXHAUSTED", "maximum agent turns were reached")
        self.agent_turns += 1

    def usage(self, tool_calls: int) -> dict[str, int | float]:
        return {
            "agent_turns": self.agent_turns,
            "tool_calls": tool_calls,
            "research_rounds": self.research_rounds,
            "specialist_calls": self.specialist_calls,
            "no_gain_steps": self.no_gain_steps,
            "elapsed_ms": int((time.monotonic() - self.started) * 1000),
        }


class LegalOrchestrator:
    def __init__(
        self,
        repository: CaseRepository,
        core: LegalCoreAdapter,
        tools: GuardedToolExecutor,
        guardrails: GuardrailEngine,
        citator: CitatorEngine,
        model_provider: ModelProvider,
        budgets: RunBudgets,
    ) -> None:
        self.repository = repository
        self.core = core
        self.tools = tools
        self.guardrails = guardrails
        self.citator = citator
        self.model_provider = model_provider
        self.budgets = budgets
        self.agent_controller = AgentRunController(
            repository,
            core,
            tools,
            guardrails,
            AgentPlanner(model_provider),
            budgets,
        )

    def _invoke(
        self,
        run_id: str,
        case_id: str,
        index: int,
        tool_id: str,
        arguments: dict[str, Any],
        actor: ActorContext,
        tool_budget: ToolCallBudget,
    ) -> dict[str, Any]:
        result = self.tools.execute(
            ToolInvocation(
                tool_id=tool_id,
                case_id=case_id,
                request_id=f"{run_id}-{index:03d}",
                actor=actor,
                arguments=arguments,
                run_id=run_id,
            ),
            tool_budget,
        )
        if not result.ok:
            error = result.error or {"code": "TOOL_FAILED_CLOSED", "message": "tool failed closed"}
            if error.get("code") == "INCOMPLETE_BUDGET_EXHAUSTED":
                raise BudgetExceededError(str(error["code"]), str(error["message"]))
            raise LegalAgentError(str(error["code"]), str(error["message"]), retryable=bool(error.get("retryable")))
        return result.result

    def _trace_state(self, case_id: str, run_id: str, state: str, details: dict[str, Any] | None = None) -> None:
        self.repository.record_audit(
            case_id=case_id,
            run_id=run_id,
            actor_class=AuthorizationClass.SYSTEM.value,
            event_type="ORCHESTRATOR.STATE",
            subject_id=state,
            details={"state": state, **(details or {})},
        )

    def _completed_gates(self, required: list[str], affirmative_citators: bool) -> list[str]:
        safe_tokens = {"case-id", "privacy", "anti-loop", "state-integrity"}
        completed = []
        for gate in required:
            normalized = gate.casefold().replace("_", "-")
            if normalized in safe_tokens:
                completed.append(gate)
            elif affirmative_citators and any(token in normalized for token in ("source", "authority", "temporal", "jurisdiction", "citator")):
                completed.append(gate)
        return completed

    def _deterministic_advisory(
        self,
        case_id: str,
        workflow_ids: list[str],
        blockers: list[Blocker],
        record_counts: dict[str, int],
    ) -> str:
        lines = [
            "این خروجی صرفاً تحلیلی و مشورتی است و هیچ اقدام خارجی، ثبت، ارسال، امضا یا پرداختی انجام نشده است.",
            f"پروندهٔ ساختاریافته: {case_id}",
            "گردش‌کارهای فعال: " + (", ".join(workflow_ids) if workflow_ids else "هیچ"),
            "وضعیت داده: " + ", ".join(f"{key}={value}" for key, value in sorted(record_counts.items())),
        ]
        if blockers:
            lines.append("وابستگی‌ها/موانع حل‌نشده:")
            lines.extend(f"- {item.code}: {item.message}" for item in blockers)
            lines.append("تا رفع این موارد، هیچ گزارهٔ قطعی دربارهٔ قانون جاری یا مهلت/اقدام قضایی ارائه نمی‌شود.")
        else:
            lines.append("کنترل‌های محلی این اجرای محدود تکمیل شد؛ صحت حقوقی نهایی همچنان نیازمند بررسی وکیل/کارشناس واجد صلاحیت است.")
        return "\n".join(lines)

    def run(self, case_id: str, request: RunRequest) -> RunResult:
        self.core.load_core()
        self.repository.get_case(case_id)
        budget = RunBudget(self.budgets)
        tool_budget = ToolCallBudget(self.budgets.max_tool_calls_per_run)
        task_hash = hashlib.sha256(request.task.encode("utf-8")).hexdigest()
        run_id = self.repository.create_run(case_id, task_hash, self.budgets.as_dict())
        created_at = now_iso()
        tools_executed: list[str] = []
        workflow_ids: list[str] = []
        source_snapshot_ids: list[str] = []
        blockers: list[Blocker] = []
        pending: list[str] = []
        status = RunStatus.FAILED_CLOSED
        advisory = ""
        actor = request.actor
        try:
            self._trace_state(case_id, run_id, "CASE_RESOLVED")
            findings = self.guardrails.screen_user_request(request.task)
            if findings:
                blockers = [Blocker(code=item.code, message=item.message, required_next_step="Ask for lawful, truthful, advisory assistance or seek a qualified lawyer.") for item in findings]
                status = RunStatus.BLOCKED_GUARDRAIL
                advisory = self._deterministic_advisory(case_id, [], blockers, {})
                self._trace_state(case_id, run_id, "GUARDRAIL_BLOCKED", {"finding_codes": [item.code for item in findings]})
            else:
                # A configured model does not receive the baseline's direct
                # deterministic tool path.  It enters the host-owned bounded
                # planner/policy/executor controller instead.
                if self.model_provider.availability().available:
                    return self.agent_controller.run(run_id, case_id, request, created_at)
                budget.check_time()
                documents = self.repository.list_records(case_id, RecordType.DOCUMENT_VERSION, include_stale=False)
                stale = [record for record in self.repository.list_records(case_id, limit=1000) if record.state is RecordState.STALE]
                question_result = self._invoke(
                    run_id,
                    case_id,
                    1,
                    "compile_legal_questions",
                    {"questions": [{"text": request.task, "source_record_ids": [item.record_id for item in documents[:20]]}], "origin": "USER_TASK"},
                    actor,
                    tool_budget,
                )
                tools_executed.append("compile_legal_questions")
                question_id = question_result["questions"][0]["record_id"]
                selection = self._invoke(
                    run_id,
                    case_id,
                    2,
                    "select_workflows",
                    {"intent": request.task, "requested_workflow_ids": request.requested_workflow_ids},
                    actor,
                    tool_budget,
                )
                tools_executed.append("select_workflows")
                workflow_ids = selection["workflow_ids"]
                required_gates = selection["required_gates"]
                required_edges = selection["required_edges"]
                self._trace_state(case_id, run_id, "WORKFLOWS_SELECTED", {"workflow_ids": workflow_ids})

                availability = self.model_provider.availability()
                model_plan = None
                if availability.available:
                    budget.model_turn()
                    model_plan = self.model_provider.plan(
                        request.task,
                        {
                            "case_id": case_id,
                            "document_count": len(documents),
                            "stale_record_count": len(stale),
                            "workflow_ids": workflow_ids,
                        },
                    )
                else:
                    pending.append("Actual model execution: Pending — " + availability.reason)

                needs_current_law = any(workflow_id in {"WF-RESEARCH-CURRENT-LAW", "WF-RESEARCH-LEGAL-PROPOSITION"} for workflow_id in workflow_ids)
                citator_states = self.citator.current_states(case_id)
                verified_snapshot_ids = self.citator.affirmative_snapshot_ids(case_id, question_id)
                affirmative = bool(verified_snapshot_ids)
                if needs_current_law and not affirmative:
                    plan = self._invoke(
                        run_id,
                        case_id,
                        3,
                        "plan_legal_research",
                        {
                            "question_id": question_id,
                            "proposition": request.task,
                            "jurisdiction": "Iran",
                            "as_of_date": request.as_of_date or created_at[:10],
                            "authority_classes": ["official legislation/publication", "official decisions where relevant"],
                        },
                        actor,
                        tool_budget,
                    )
                    tools_executed.append("plan_legal_research")
                    blockers.append(Blocker(code="OFFICIAL_SOURCE_UNAVAILABLE", message="No affirmative current/historical official-source Citator set is present for this proposition.", required_next_step="Retrieve and snapshot the relevant official source through a verified adapter, then run Citator checks."))
                    self._trace_state(case_id, run_id, "RESEARCH_BLOCKED", {"research_plan_id": plan["research_plan"]["record_id"]})

                facts = self.repository.list_records(case_id, RecordType.FACT, include_stale=False)
                if facts:
                    self._invoke(run_id, case_id, 4, "build_contradiction_matrix", {}, actor, tool_budget)
                    tools_executed.append("build_contradiction_matrix")

                completed_gates = self._completed_gates(required_gates, affirmative)
                gate_check = self._invoke(run_id, case_id, 5, "validate_required_gates", {"workflow_ids": workflow_ids, "completed_gates": completed_gates}, actor, tool_budget)
                tools_executed.append("validate_required_gates")
                edge_check = self._invoke(run_id, case_id, 6, "validate_required_edges", {"workflow_ids": workflow_ids, "completed_edges": []}, actor, tool_budget)
                tools_executed.append("validate_required_edges")
                if gate_check["missing_gates"]:
                    blockers.append(Blocker(code="REQUIRED_GATES_PENDING", message="Protected-core required gates remain unresolved: " + ", ".join(gate_check["missing_gates"][:12]), required_next_step="Supply and validate the missing evidence/state; do not bypass the gates."))
                if edge_check["missing_edges"]:
                    blockers.append(Blocker(code="REQUIRED_EDGES_PENDING", message="Protected-core required edges remain unresolved: " + ", ".join(edge_check["missing_edges"][:12]), required_next_step="Create the required traceable relationships in the case store."))
                if stale:
                    blockers.append(Blocker(code="STALE_DEPENDENCIES", message=f"{len(stale)} current dependency branches are stale.", required_next_step="Recompute only the affected questions/conclusions/drafts."))

                current_records = self.repository.list_records(case_id, limit=1000)
                counts: dict[str, int] = {}
                for record in current_records:
                    counts[record.record_type.value] = counts.get(record.record_type.value, 0) + 1
                evidence_summary = {
                    "case_id": case_id,
                    "workflow_ids": workflow_ids,
                    "record_counts": counts,
                    "blocker_codes": [item.code for item in blockers],
                    "citator_states": [state.value for state in citator_states],
                    "model_plan": model_plan.model_dump(mode="json") if model_plan else None,
                    "external_action_performed": False,
                }
                model_advisory = None
                if availability.available:
                    budget.model_turn()
                    model_advisory = self.model_provider.compose_advisory(request.task, evidence_summary)
                if model_advisory:
                    self.guardrails.validate_model_advisory(
                        model_advisory.advisory,
                        model_advisory.definitive_current_law,
                        model_advisory.cited_snapshot_ids,
                        citator_states,
                        verified_snapshot_ids,
                    )
                    advisory = model_advisory.advisory
                    pending.extend(model_advisory.limitations)
                    source_snapshot_ids.extend(model_advisory.cited_snapshot_ids)
                else:
                    advisory = self._deterministic_advisory(case_id, workflow_ids, blockers, counts)
                if any(item.code == "OFFICIAL_SOURCE_UNAVAILABLE" for item in blockers):
                    status = RunStatus.INCOMPLETE_SOURCE_UNAVAILABLE
                elif blockers:
                    status = RunStatus.INCOMPLETE_GATES_PENDING
                else:
                    status = RunStatus.COMPLETE_ADVISORY

                self.repository.create_record(
                    case_id,
                    RecordType.WORKFLOW_RUN,
                    {
                        "run_id": run_id,
                        "workflow_ids": workflow_ids,
                        "question_id": question_id,
                        "status": status.value,
                        "blocker_codes": [item.code for item in blockers],
                        "task_sha256": task_hash,
                        "external_action_performed": False,
                    },
                    {"source": "legal-orchestrator"},
                    status=status.value,
                    state=RecordState.PENDING if blockers else RecordState.CURRENT,
                    dependencies=[(question_id, "QUESTION->WORKFLOW-RUN")],
                )
                self._trace_state(case_id, run_id, "ADVISORY_READY", {"status": status.value, "blocker_codes": [item.code for item in blockers]})
        except BudgetExceededError as exc:
            status = RunStatus.INCOMPLETE_BUDGET_EXHAUSTED
            blockers.append(Blocker(code=exc.code, message=exc.message, required_next_step="Inspect completed work, resolve the loop/no-gain cause, and start a new bounded run."))
            advisory = self._deterministic_advisory(case_id, workflow_ids, blockers, {})
            self._trace_state(case_id, run_id, "BUDGET_EXHAUSTED")
        except LegalAgentError as exc:
            status = RunStatus.FAILED_CLOSED
            blockers.append(Blocker(code=exc.code, message=exc.message, required_next_step="Inspect the privacy-minimized run trace and resolve the typed failure before retry."))
            advisory = self._deterministic_advisory(case_id, workflow_ids, blockers, {})
            self._trace_state(case_id, run_id, "FAILED_CLOSED", {"error_code": exc.code})
        except Exception:
            status = RunStatus.FAILED_CLOSED
            blockers.append(Blocker(code="RUN_FAILED_CLOSED", message="The run failed closed; no unverified result was accepted.", required_next_step="Inspect diagnostics and run the relevant regression before retry."))
            advisory = self._deterministic_advisory(case_id, workflow_ids, blockers, {})
            self._trace_state(case_id, run_id, "FAILED_CLOSED", {"error_code": "RUN_FAILED_CLOSED"})

        completed_at = now_iso()
        result = RunResult(
            run_id=run_id,
            case_id=case_id,
            status=status,
            advisory=advisory,
            blockers=blockers,
            evidence=AuditEvidence(
                tools_executed=tools_executed,
                workflow_ids=workflow_ids,
                source_snapshot_ids=source_snapshot_ids,
                citator_states=self.citator.current_states(case_id),
                pending_items=pending,
            ),
            budget_usage=budget.usage(tool_budget.used),
            created_at=created_at,
            completed_at=completed_at,
        )
        self.repository.update_run(run_id, case_id, result.status.value, result.model_dump(mode="json"))
        return result
