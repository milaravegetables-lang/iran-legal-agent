"""Tool contract data structures."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from ..models import AuthorizationClass


@dataclass(frozen=True, slots=True)
class ToolSpec:
    tool_id: str
    family: str
    description: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    reads: tuple[str, ...]
    writes: tuple[str, ...]
    case_scope: str
    authorization_class: AuthorizationClass
    preconditions: tuple[str, ...]
    guardrails: tuple[str, ...]
    error_codes: tuple[str, ...]
    timeout_seconds: int
    retry_limit: int
    idempotency: str
    audit_event: str
    fail_closed_rule: str

    def as_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["authorization_class"] = self.authorization_class.value
        for key in ("reads", "writes", "preconditions", "guardrails", "error_codes"):
            value[key] = list(value[key])
        return value
