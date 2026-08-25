from __future__ import annotations

import base64
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from typing import Any

from iran_legal_agent.config import RunBudgets, RuntimeConfig
from iran_legal_agent.models import ActorContext, AuthorizationClass, CaseCreateRequest, ToolInvocation
from iran_legal_agent.service import LegalAgentService


RUNTIME_ROOT = Path(__file__).resolve().parents[1]


def make_config(data_root: Path, *, budgets: RunBudgets | None = None) -> RuntimeConfig:
    return RuntimeConfig(
        runtime_root=RUNTIME_ROOT,
        data_root=data_root.resolve(),
        core_root=(RUNTIME_ROOT / "vendor" / "legal-core" / "v2.0.0-rc2").resolve(),
        migration_root=(RUNTIME_ROOT / "migrations").resolve(),
        database_path=(data_root / "test.sqlite3").resolve(),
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
        budgets=budgets or RunBudgets(),
    )


class RuntimeTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="iran-legal-test-")
        self.data_root = Path(self.temp.name)
        self.service = LegalAgentService(make_config(self.data_root))
        self.actor = ActorContext(actor_id="test-operator", authorization_class=AuthorizationClass.LEGAL_OPERATOR)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def create_case(self, title: str = "Synthetic case") -> str:
        case = self.service.create_case(
            CaseCreateRequest(
                title=title,
                metadata={"synthetic": True},
                provenance={"source": "synthetic-test"},
                idempotency_key="case-" + uuid.uuid4().hex,
            ),
            self.actor,
        )
        return case["case_id"]

    def invoke(
        self,
        tool_id: str,
        case_id: str,
        arguments: dict[str, Any],
        *,
        actor: ActorContext | None = None,
        request_id: str | None = None,
    ):
        return self.service.tools.execute(
            ToolInvocation(
                tool_id=tool_id,
                case_id=case_id,
                request_id=request_id or "test-" + uuid.uuid4().hex,
                actor=actor or self.actor,
                arguments=arguments,
            )
        )

    @staticmethod
    def b64(data: bytes) -> str:
        return base64.b64encode(data).decode("ascii")

    @staticmethod
    def read_json(path: Path) -> dict[str, Any]:
        return json.loads(path.read_text(encoding="utf-8"))
