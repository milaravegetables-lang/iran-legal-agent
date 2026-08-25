"""Validated environment and path configuration."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from .errors import ValidationError


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValidationError("CONFIG_INVALID", f"{name} must be a boolean")


def _safe_root(path: Path, label: str) -> Path:
    resolved = path.expanduser().resolve()
    forbidden = {Path("/").resolve(), Path.home().resolve()}
    if resolved in forbidden or len(resolved.parts) < 3:
        raise ValidationError("CONFIG_UNSAFE_PATH", f"{label} is too broad")
    return resolved


def _qualification_references(raw: str | None) -> tuple[tuple[str, str, str], ...]:
    if not raw:
        return ()
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValidationError("CONFIG_INVALID", "IRAN_LEGAL_ADAPTER_QUALIFICATION_REFS must be a JSON object") from exc
    if not isinstance(value, dict):
        raise ValidationError("CONFIG_INVALID", "adapter qualification references must be a JSON object")
    rows: list[tuple[str, str, str]] = []
    for source_id, reference in value.items():
        if (
            not isinstance(source_id, str)
            or not re.fullmatch(r"SA-[A-Z0-9][A-Z0-9-]{2,63}", source_id)
            or not isinstance(reference, dict)
            or set(reference) != {"artifact_id", "sha256"}
            or not isinstance(reference.get("artifact_id"), str)
            or not re.fullmatch(r"AQ-[A-Z0-9][A-Z0-9-]{2,63}", reference["artifact_id"])
            or not isinstance(reference.get("sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", reference["sha256"])
        ):
            raise ValidationError("CONFIG_INVALID", "adapter qualification reference is malformed")
        rows.append((source_id, reference["artifact_id"], reference["sha256"]))
    return tuple(sorted(rows))


@dataclass(frozen=True, slots=True)
class RunBudgets:
    # Baseline deterministic-orchestrator limits retained for compatibility.
    max_agent_turns: int = 12
    max_tool_calls_per_run: int = 64
    max_research_rounds: int = 3
    max_specialist_calls: int = 4
    max_question_fanout: int = 24
    max_document_batch: int = 20
    max_retry_per_tool: int = 1
    max_no_gain_steps: int = 2
    run_timeout_seconds: int = 120
    # v0.2 agentic limits.  These are intentionally smaller than the legacy
    # deterministic limits because each model proposal is an untrusted input.
    max_model_turns: int = 8
    max_approved_tool_calls: int = 12
    max_rejected_proposals: int = 3
    max_replan_attempts: int = 3
    max_identical_proposals: int = 2
    run_wallclock_timeout_seconds: int = 60
    max_archive_entries: int = 5_000
    max_archive_compressed_bytes: int = 512 * 1024 * 1024
    max_archive_expanded_bytes: int = 1024 * 1024 * 1024
    max_single_archive_member_bytes: int = 128 * 1024 * 1024
    max_test_cases_per_suite: int = 500
    max_assertions_per_test: int = 100
    max_validation_recursion_depth: int = 64
    max_subprocess_time_seconds: int = 120
    max_total_validation_time_seconds: int = 900

    def as_dict(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in self.__dataclass_fields__}


@dataclass(frozen=True, slots=True)
class RuntimeConfig:
    runtime_root: Path
    data_root: Path
    core_root: Path
    migration_root: Path
    database_path: Path
    model_provider: str
    model_id: str | None
    external_tracing: bool
    store_raw_model_content: bool
    api_host: str
    api_port: int
    api_token: str | None
    official_hosts: tuple[str, ...]
    runtime_verified_source_ids: tuple[str, ...]
    max_document_bytes: int
    max_archive_uncompressed_bytes: int
    max_source_response_bytes: int
    source_timeout_seconds: int
    budgets: RunBudgets
    adapter_qualification_root: Path | None = None
    adapter_qualification_references: tuple[tuple[str, str, str], ...] = ()

    @classmethod
    def from_env(cls, runtime_root: Path | None = None, data_root: Path | None = None) -> "RuntimeConfig":
        root = _safe_root(
            runtime_root or Path(os.getenv("IRAN_LEGAL_RUNTIME_ROOT", Path.cwd())),
            "runtime_root",
        )
        defaults_path = root / "config" / "runtime-defaults.json"
        if not defaults_path.is_file():
            raise ValidationError("CONFIG_MISSING", f"runtime defaults not found under {root}")
        defaults = json.loads(defaults_path.read_text(encoding="utf-8"))
        private_root = _safe_root(
            data_root or Path(os.getenv("IRAN_LEGAL_DATA_ROOT", root / "runtime-data")),
            "data_root",
        )
        core_root = _safe_root(
            Path(os.getenv("IRAN_LEGAL_CORE_ROOT", root / "vendor" / "legal-core" / "v2.0.0-rc2")),
            "core_root",
        )
        provider = os.getenv("IRAN_LEGAL_MODEL_PROVIDER", defaults["model"]["provider"]).strip().lower()
        if provider not in {"none", "openai-responses", "test"}:
            raise ValidationError("CONFIG_INVALID", "unsupported model provider")
        model_id = os.getenv("IRAN_LEGAL_MODEL_ID") or defaults["model"].get("model_id")
        if provider == "openai-responses" and not model_id:
            raise ValidationError("CONFIG_INVALID", "a model ID is required for the configured provider")
        host = os.getenv("IRAN_LEGAL_API_HOST", defaults["api"]["host"])
        token = os.getenv("IRAN_LEGAL_API_TOKEN") or None
        if host not in {"127.0.0.1", "localhost", "::1"} and not token:
            raise ValidationError("CONFIG_AUTH_REQUIRED", "non-loopback API bind requires IRAN_LEGAL_API_TOKEN")
        budget_values = defaults["budgets"]
        budgets = RunBudgets(**budget_values)
        official_hosts = tuple(sorted({x.strip().lower() for x in os.getenv("IRAN_LEGAL_OFFICIAL_HOSTS", "").split(",") if x.strip()}))
        verified_ids = tuple(sorted({x.strip() for x in os.getenv("IRAN_LEGAL_RUNTIME_VERIFIED_SOURCE_IDS", "").split(",") if x.strip()}))
        qualification_root = _safe_root(
            Path(os.getenv("IRAN_LEGAL_ADAPTER_QUALIFICATION_ROOT", private_root / "adapter-qualifications")),
            "adapter_qualification_root",
        )
        qualification_references = _qualification_references(os.getenv("IRAN_LEGAL_ADAPTER_QUALIFICATION_REFS"))
        return cls(
            runtime_root=root,
            data_root=private_root,
            core_root=core_root,
            migration_root=root / "migrations",
            database_path=private_root / defaults["database_filename"],
            model_provider=provider,
            model_id=model_id,
            external_tracing=_bool("IRAN_LEGAL_EXTERNAL_TRACING", defaults["privacy"]["external_tracing"]),
            store_raw_model_content=_bool("IRAN_LEGAL_STORE_RAW_MODEL_CONTENT", defaults["privacy"]["store_raw_model_content"]),
            api_host=host,
            api_port=int(os.getenv("IRAN_LEGAL_API_PORT", str(defaults["api"]["port"]))),
            api_token=token,
            official_hosts=official_hosts,
            runtime_verified_source_ids=verified_ids,
            max_document_bytes=int(defaults["max_document_bytes"]),
            max_archive_uncompressed_bytes=int(defaults["max_archive_uncompressed_bytes"]),
            max_source_response_bytes=int(defaults["max_source_response_bytes"]),
            source_timeout_seconds=int(defaults["source_timeout_seconds"]),
            budgets=budgets,
            adapter_qualification_root=qualification_root,
            adapter_qualification_references=qualification_references,
        )

    def ensure_private_directories(self) -> None:
        self.data_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        for name in ("cases", "snapshots", "traces", "backups", "tmp"):
            (self.data_root / name).mkdir(exist_ok=True, mode=0o700)
        if self.adapter_qualification_root is not None:
            self.adapter_qualification_root.mkdir(parents=True, exist_ok=True, mode=0o700)
