"""Strict shared data contracts."""
from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, validate_assignment=True)


class RecordType(StrEnum):
    CASE = "CASE"
    MATTER = "MATTER"
    ENTITY = "ENTITY"
    ROLE_AT_EVENT = "ROLE_AT_EVENT"
    FACT = "FACT"
    ALLEGATION = "ALLEGATION"
    EVIDENCE = "EVIDENCE"
    DOCUMENT = "DOCUMENT"
    DOCUMENT_VERSION = "DOCUMENT_VERSION"
    EVENT = "EVENT"
    TIMELINE = "TIMELINE"
    LEGAL_QUESTION = "LEGAL_QUESTION"
    WORKFLOW_RUN = "WORKFLOW_RUN"
    AUTHORITY = "AUTHORITY"
    SOURCE_SNAPSHOT = "SOURCE_SNAPSHOT"
    SOURCE_WATCH = "SOURCE_WATCH"
    SOURCE_CHANGE = "SOURCE_CHANGE"
    CITATOR_RESULT = "CITATOR_RESULT"
    PROCEDURE_STATE = "PROCEDURE_STATE"
    DEADLINE = "DEADLINE"
    EXPERT_ITEM = "EXPERT_ITEM"
    CALCULATION = "CALCULATION"
    DRAFT = "DRAFT"
    HUMAN_REVIEW = "HUMAN_REVIEW"
    INCIDENT = "INCIDENT"
    REGRESSION = "REGRESSION"
    RUN_TRACE = "RUN_TRACE"


class RecordState(StrEnum):
    CURRENT = "CURRENT"
    PENDING = "PENDING"
    BLOCKED = "BLOCKED"
    STALE = "STALE"
    SUPERSEDED = "SUPERSEDED"
    INVALID = "INVALID"


class AuthorizationClass(StrEnum):
    PUBLIC_READ = "PUBLIC_READ"
    CASE_READER = "CASE_READER"
    CASE_EDITOR = "CASE_EDITOR"
    LEGAL_OPERATOR = "LEGAL_OPERATOR"
    HUMAN_REVIEWER = "HUMAN_REVIEWER"
    SYSTEM = "SYSTEM"


class HumanReviewState(StrEnum):
    NOT_REQUIRED = "NOT_REQUIRED"
    RECOMMENDED = "RECOMMENDED"
    REQUIRED = "REQUIRED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    PENDING = "PENDING"


class CitatorState(StrEnum):
    VALID_CURRENT = "VALID_CURRENT"
    VALID_HISTORICAL = "VALID_HISTORICAL"
    PARTIALLY_AMENDED = "PARTIALLY_AMENDED"
    REPEALED = "REPEALED"
    SUPERSEDED = "SUPERSEDED"
    CONFLICT_UNRESOLVED = "CONFLICT_UNRESOLVED"
    EVENT_DATE_MISMATCH = "EVENT_DATE_MISMATCH"
    PROCEDURAL_DATE_MISMATCH = "PROCEDURAL_DATE_MISMATCH"
    JURISDICTION_MISMATCH = "JURISDICTION_MISMATCH"
    SPAN_NOT_SUPPORTIVE = "SPAN_NOT_SUPPORTIVE"
    INCOMPLETE_RENDERING = "INCOMPLETE_RENDERING"
    UNVERIFIED = "UNVERIFIED"
    OFFICIAL_SOURCE_UNAVAILABLE = "OFFICIAL_SOURCE_UNAVAILABLE"


class RunStatus(StrEnum):
    RUNNING = "RUNNING"
    COMPLETE_ADVISORY = "COMPLETE_ADVISORY"
    INCOMPLETE_BUDGET_EXHAUSTED = "INCOMPLETE_BUDGET_EXHAUSTED"
    INCOMPLETE_SOURCE_UNAVAILABLE = "INCOMPLETE_SOURCE_UNAVAILABLE"
    INCOMPLETE_GATES_PENDING = "INCOMPLETE_GATES_PENDING"
    INCOMPLETE_NEEDS_USER = "INCOMPLETE_NEEDS_USER"
    BLOCKED_GUARDRAIL = "BLOCKED_GUARDRAIL"
    BLOCKED_HUMAN_REQUIRED = "BLOCKED_HUMAN_REQUIRED"
    FAILED_CLOSED = "FAILED_CLOSED"


class CaseCreateRequest(StrictModel):
    title: str | None = Field(default=None, max_length=200)
    metadata: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=lambda: {"source": "user"})
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)


class CaseRecord(StrictModel):
    case_id: str
    version: int
    title: str | None
    metadata: dict[str, Any]
    provenance: dict[str, Any]
    status: str
    state: RecordState
    created_at: str
    updated_at: str


class RecordEnvelope(StrictModel):
    record_id: str
    case_id: str
    record_type: RecordType
    version: int
    state: RecordState
    status: str
    payload: dict[str, Any]
    provenance: dict[str, Any]
    dependency_hash: str | None
    content_hash: str
    created_at: str
    updated_at: str


class ActorContext(StrictModel):
    actor_id: str = Field(min_length=1, max_length=128)
    authorization_class: AuthorizationClass


class ToolInvocation(StrictModel):
    tool_id: str = Field(min_length=1, max_length=128)
    case_id: str = Field(min_length=8, max_length=128)
    request_id: str = Field(min_length=8, max_length=128)
    actor: ActorContext
    arguments: dict[str, Any]
    run_id: str | None = None


class ToolExecutionResult(StrictModel):
    ok: bool
    tool_id: str
    case_id: str
    result: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error: dict[str, Any] | None = None
    audit_event_id: str | None = None


class DocumentUpload(StrictModel):
    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1)
    provenance: dict[str, Any] = Field(default_factory=lambda: {"source": "user-upload"})
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=128)

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, value: str) -> str:
        if value in {".", ".."} or "/" in value or "\\" in value or "\x00" in value:
            raise ValueError("filename must be a display name, not a path")
        return value


class RunRequest(StrictModel):
    task: str = Field(min_length=1, max_length=20000)
    actor: ActorContext
    request_id: str = Field(min_length=8, max_length=128)
    requested_workflow_ids: list[str] = Field(default_factory=list, max_length=16)
    as_of_date: str | None = None


class Blocker(StrictModel):
    code: str
    message: str
    required_next_step: str | None = None


class AuditEvidence(StrictModel):
    tools_executed: list[str] = Field(default_factory=list)
    workflow_ids: list[str] = Field(default_factory=list)
    source_snapshot_ids: list[str] = Field(default_factory=list)
    citator_states: list[CitatorState] = Field(default_factory=list)
    pending_items: list[str] = Field(default_factory=list)


class RunResult(StrictModel):
    run_id: str
    case_id: str
    status: RunStatus
    advisory: str
    blockers: list[Blocker]
    evidence: AuditEvidence
    budget_usage: dict[str, int | float]
    created_at: str
    completed_at: str
