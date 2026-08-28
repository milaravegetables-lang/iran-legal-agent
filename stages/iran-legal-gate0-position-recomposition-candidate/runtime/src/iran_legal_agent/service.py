"""Stable application boundary shared by CLI, HTTP, tests, and MCP bridge."""
from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from .calculations import CalculationEngine
from .citator import CitatorEngine
from .config import RuntimeConfig
from .core_adapter import LegalCoreAdapter
from .freshness import SourceFreshnessEngine
from .guardrails import GuardrailEngine
from .ingestion import DocumentIngestor
from .model_provider import build_model_provider
from .models import (
    ActorContext,
    AuthorizationClass,
    CaseCreateRequest,
    DocumentUpload,
    RecordState,
    RecordType,
    RunRequest,
    ToolInvocation,
)
from .orchestrator import LegalOrchestrator
from .repository import CaseRepository
from .sources import OfficialSourceEngine
from .tools.executor import GuardedToolExecutor
from .tools.handlers_case import CaseDocumentHandlers
from .tools.handlers_draft import DraftDiagnosticHandlers
from .tools.handlers_legal import LegalAnalysisHandlers
from .version import BASELINE_RUNTIME_VERSION, RUNTIME_VERSION, SOURCE_FRESHNESS_CONTRACT_VERSION, TOOL_CONTRACT_BASELINE_VERSION


class LegalAgentService:
    def __init__(self, config: RuntimeConfig) -> None:
        self.config = config
        config.ensure_private_directories()
        self.repository = CaseRepository(config.database_path, config.migration_root)
        self.core = LegalCoreAdapter(config.core_root)
        self.guardrails = GuardrailEngine()
        self.ingestor = DocumentIngestor(config, self.repository, self.guardrails)
        self.sources = OfficialSourceEngine(config, self.repository, self.core, self.guardrails)
        self.freshness = SourceFreshnessEngine(
            self.repository,
            config.runtime_root / "config" / "source-freshness-policy-v0.3.0-rc2.json",
        )
        self.citator = CitatorEngine(self.repository, self.core)
        self.calculations = CalculationEngine(self.repository)
        handlers = (
            CaseDocumentHandlers(self.repository, self.ingestor),
            LegalAnalysisHandlers(self.repository, self.core, self.sources, self.citator, self.calculations),
            DraftDiagnosticHandlers(self.repository, self.core, self.guardrails),
        )
        self.tools = GuardedToolExecutor(self.repository, self.core, self.guardrails, handlers)
        self.model_provider = build_model_provider(config)
        self.orchestrator = LegalOrchestrator(
            self.repository,
            self.core,
            self.tools,
            self.guardrails,
            self.citator,
            self.model_provider,
            config.budgets,
        )
        self.core.load_core()

    @classmethod
    def from_env(cls, runtime_root: Path | None = None, data_root: Path | None = None) -> "LegalAgentService":
        return cls(RuntimeConfig.from_env(runtime_root, data_root))

    @staticmethod
    def local_actor(actor_id: str = "local-operator", role: AuthorizationClass = AuthorizationClass.LEGAL_OPERATOR) -> ActorContext:
        return ActorContext(actor_id=actor_id, authorization_class=role)

    def create_case(self, request: CaseCreateRequest, actor: ActorContext | None = None) -> dict[str, Any]:
        actual_actor = actor or self.local_actor(role=AuthorizationClass.CASE_EDITOR)
        result = self.tools.execute(
            ToolInvocation(
                tool_id="create_case",
                case_id="case_pending",
                request_id=request.idempotency_key or "create-" + uuid.uuid4().hex,
                actor=actual_actor,
                arguments=request.model_dump(mode="json"),
            )
        )
        if not result.ok:
            from .errors import LegalAgentError
            error = result.error or {"code": "TOOL_FAILED_CLOSED", "message": "case creation failed"}
            raise LegalAgentError(str(error["code"]), str(error["message"]))
        return result.result["case"]

    def get_case(self, case_id: str) -> dict[str, Any]:
        return self.repository.get_case(case_id).model_dump(mode="json")

    def add_document(self, case_id: str, upload: DocumentUpload, actor: ActorContext | None = None) -> dict[str, Any]:
        actual_actor = actor or self.local_actor(role=AuthorizationClass.CASE_EDITOR)
        result = self.tools.execute(
            ToolInvocation(
                tool_id="register_document",
                case_id=case_id,
                request_id=upload.idempotency_key or "document-" + uuid.uuid4().hex,
                actor=actual_actor,
                arguments=upload.model_dump(mode="json"),
            )
        )
        if not result.ok:
            from .errors import LegalAgentError
            error = result.error or {"code": "TOOL_FAILED_CLOSED", "message": "document registration failed"}
            raise LegalAgentError(str(error["code"]), str(error["message"]))
        return result.result

    def run(self, case_id: str, request: RunRequest) -> dict[str, Any]:
        self.freshness.reconcile_expired(case_id)
        return self.orchestrator.run(case_id, request).model_dump(mode="json")

    def get_run(self, case_id: str, run_id: str) -> dict[str, Any]:
        return self.repository.get_run(run_id, case_id)

    def get_state(self, case_id: str) -> dict[str, Any]:
        self.freshness.reconcile_expired(case_id)
        actor = self.local_actor(role=AuthorizationClass.CASE_READER)
        result = self.tools.execute(ToolInvocation(tool_id="get_case_state", case_id=case_id, request_id="state-" + uuid.uuid4().hex, actor=actor, arguments={}))
        return result.result if result.ok else {"error": result.error}

    def get_timeline(self, case_id: str) -> list[dict[str, Any]]:
        return [record.model_dump(mode="json") for record in self.repository.list_records(case_id, RecordType.TIMELINE, include_stale=True)]

    def get_questions(self, case_id: str) -> list[dict[str, Any]]:
        return [record.model_dump(mode="json") for record in self.repository.list_records(case_id, RecordType.LEGAL_QUESTION, include_stale=True)]

    def get_drafts(self, case_id: str, include_stale: bool = False) -> list[dict[str, Any]]:
        self.freshness.reconcile_expired(case_id)
        return [record.model_dump(mode="json") for record in self.repository.list_records(case_id, RecordType.DRAFT, include_stale=include_stale)]

    def get_current_draft(self, case_id: str) -> dict[str, Any] | None:
        self.freshness.reconcile_expired(case_id)
        drafts = [record for record in self.repository.list_records(case_id, RecordType.DRAFT, include_stale=False) if record.payload.get("kind") == "ADVISORY_DRAFT" and record.state is RecordState.CURRENT]
        if not drafts:
            return None
        freshness = self.freshness.status(case_id)
        supporting = [row for row in freshness["watches"] if row["may_support_current_law"]]
        result = drafts[-1].model_dump(mode="json")
        result["current_law_output_contract"] = {
            "may_claim_current_law": bool(supporting),
            "as_of": max((row["as_of"] for row in supporting if isinstance(row.get("as_of"), str)), default=None),
            "sources": supporting,
            "blockers": [row["blocker"] for row in freshness["watches"] if row.get("blocker")],
            "scope": freshness["currentness_scope"],
        }
        return result

    def register_source_watch(
        self,
        case_id: str,
        snapshot_id: str,
        document_key: str,
        tier: str = "P0",
        *,
        observed_at: str | None = None,
    ) -> dict[str, Any]:
        return self.freshness.register_watch(case_id, snapshot_id, document_key, tier, observed_at=observed_at)

    def observe_source_snapshot(
        self,
        case_id: str,
        watch_id: str,
        candidate_snapshot_id: str,
        document_key: str,
        *,
        observed_at: str | None = None,
    ) -> dict[str, Any]:
        return self.freshness.observe_snapshot(
            case_id,
            watch_id,
            candidate_snapshot_id,
            document_key,
            observed_at=observed_at,
        )

    def get_source_freshness(self, case_id: str, *, observed_at: str | None = None) -> dict[str, Any]:
        return self.freshness.status(case_id, observed_at=observed_at)

    def list_blockers(self, case_id: str) -> list[dict[str, Any]]:
        self.freshness.reconcile_expired(case_id)
        blockers = []
        for record in self.repository.list_records(case_id, limit=1000):
            if record.state in {RecordState.BLOCKED, RecordState.STALE, RecordState.INVALID} or "BLOCK" in record.status or "PENDING" in record.status:
                blockers.append({"record_id": record.record_id, "record_type": record.record_type.value, "state": record.state.value, "status": record.status})
        return blockers

    def verify(self) -> dict[str, Any]:
        return {
            "runtime_version": RUNTIME_VERSION,
            "version_boundaries": {
                "baseline_runtime_version": BASELINE_RUNTIME_VERSION,
                "source_freshness_contract_version": SOURCE_FRESHNESS_CONTRACT_VERSION,
                "tool_contract_baseline_version": TOOL_CONTRACT_BASELINE_VERSION,
                "legal_core_version": self.core.identity["LEGAL_CORE_VERSION"],
            },
            "legal_core": self.core.identity,
            "database": self.repository.integrity_check(),
            "tool_count": len(__import__("iran_legal_agent.tools.catalog", fromlist=["TOOL_CATALOG"]).TOOL_CATALOG),
            "model": self.model_provider.availability().as_dict(),
            "source_adapter_statuses": self.sources.list_statuses(),
            "source_freshness": {
                "runtime_network_fetch_enabled": self.freshness.runtime_network_fetch_enabled,
                "automatic_legal_effect_promotion": self.freshness.automatic_legal_effect_promotion,
            },
            "external_actions": False,
        }
