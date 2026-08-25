"""Stable fail-closed runtime errors."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class LegalAgentError(Exception):
    code: str
    message: str
    details: dict[str, Any] | None = None
    retryable: bool = False

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"

    def safe_dict(self) -> dict[str, Any]:
        value: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
        }
        if self.details:
            value["details"] = self.details
        return value


class CoreIntegrityError(LegalAgentError):
    pass


class ScopeDeniedError(LegalAgentError):
    pass


class ValidationError(LegalAgentError):
    pass


class AuthorizationError(LegalAgentError):
    pass


class ConflictError(LegalAgentError):
    pass


class BudgetExceededError(LegalAgentError):
    pass


class SourceUnavailableError(LegalAgentError):
    pass
