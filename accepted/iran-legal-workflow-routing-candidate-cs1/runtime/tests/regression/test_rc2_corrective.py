from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from iran_legal_agent.errors import ValidationError
from iran_legal_agent.freshness import current_freshness_binding
from iran_legal_agent.models import RecordState, RecordType
from iran_legal_agent.service import LegalAgentService
from iran_legal_agent.tools.catalog import export_tool_registry
from iran_legal_agent.version import RUNTIME_VERSION

from tests.support import RuntimeTestCase, make_config
from tests.unit.test_source_freshness import complete_manifest


def iso_at(delta: timedelta = timedelta()) -> str:
    return (datetime.now(UTC) + delta).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class CorrectiveTestCase(RuntimeTestCase):
    def qualified_snapshot(
        self,
        case_id: str,
        *,
        key: str,
        url: str,
        text: bytes,
        retrieved_at: str | None = None,
    ):
        identity = {
            "schema_version": 1,
            "source_id": "SA-NAT-QAVANIN",
            "canonical_locator": url,
            "stable_document_key": key,
            "publication_key": "QAVANIN",
            "issue_key": key,
            "span_key": "FULL-DOCUMENT",
        }
        return self.service.repository.create_record(
            case_id,
            RecordType.SOURCE_SNAPSHOT,
            {
                "source_id": "SA-NAT-QAVANIN",
                "source_url": url,
                "retrieved_at": retrieved_at or iso_at(),
                "content_sha256": hashlib.sha256(text).hexdigest(),
                "content_type": "text/plain",
                "synthetic_fixture": False,
                "document_identity": identity,
                "rendition_complete": True,
                "rendition_manifest": {**complete_manifest("qualified regression fixture"), "status": "COMPLETE"},
                "adapter_verification": {
                    "official_identity": "VERIFIED",
                    "runtime_access": "VERIFIED",
                    "public_access": "VERIFIED_BY_PINNED_QUALIFICATION",
                    "document_retrieval": "VERIFIED_BY_PINNED_QUALIFICATION",
                    "historical_access": "PENDING",
                },
            },
            {"source": "bounded-regression-fixture"},
        )


class P0FreshnessRegressionTests(CorrectiveTestCase):
    def test_p0_ttl_expiry_atomically_stales_draft_before_current_read(self) -> None:
        case_id = self.create_case()
        snapshot = self.qualified_snapshot(
            case_id,
            key="LAW-42",
            url="https://qavanin.ir/Law/TreeText/?IDS=42",
            text=b"law forty two",
        )
        draft = self.service.repository.create_record(
            case_id,
            RecordType.DRAFT,
            {"kind": "ADVISORY_DRAFT", "text": "must not survive expiry"},
            {"source": "regression"},
            dependencies=[(snapshot.record_id, "SNAPSHOT->DRAFT")],
        )
        watch = self.service.register_source_watch(case_id, snapshot.record_id, "LAW-42")["watch"]
        payload = dict(watch["payload"])
        payload["next_check_due_at"] = iso_at(timedelta(minutes=-1))
        self.service.repository.update_record(
            case_id,
            watch["record_id"],
            payload,
            {"source": "regression-expiry-setup"},
            status=watch["status"],
            state=RecordState.CURRENT,
            invalidate_dependents=False,
        )

        self.assertIsNone(self.service.get_current_draft(case_id))
        self.assertEqual(self.service.repository.get_record(case_id, draft.record_id).state, RecordState.STALE)
        expired = self.service.repository.get_record(case_id, watch["record_id"])
        self.assertEqual(expired.status, "DUE_FOR_CHECK")
        self.assertEqual(expired.state, RecordState.PENDING)

    def test_p0_future_or_caller_controlled_observation_time_is_rejected(self) -> None:
        case_id = self.create_case()
        snapshot = self.qualified_snapshot(
            case_id,
            key="LAW-42",
            url="https://qavanin.ir/Law/TreeText/?IDS=42",
            text=b"law forty two",
        )
        with self.assertRaises(ValidationError) as caught:
            self.service.register_source_watch(
                case_id,
                snapshot.record_id,
                "LAW-42",
                observed_at="2099-01-01T00:00:00Z",
            )
        self.assertEqual(caught.exception.code, "SOURCE_FRESHNESS_TIME_UNTRUSTED")
        watch = self.service.register_source_watch(case_id, snapshot.record_id, "LAW-42")["watch"]
        older = self.qualified_snapshot(
            case_id,
            key="LAW-42",
            url="https://qavanin.ir/Law/TreeText/?IDS=42",
            text=b"law forty two",
            retrieved_at=iso_at(timedelta(days=-1)),
        )
        with self.assertRaises(ValidationError) as rollback:
            self.service.observe_source_snapshot(case_id, watch["record_id"], older.record_id, "LAW-42")
        self.assertEqual(rollback.exception.code, "SOURCE_FRESHNESS_TIME_ROLLBACK")

    def test_p0_same_host_different_document_identity_is_rejected(self) -> None:
        case_id = self.create_case()
        with self.assertRaises(ValidationError) as malformed:
            self.service.sources.store_snapshot(
                case_id,
                "SYNTHETIC-FIXTURE",
                "https://fixture.invalid/law/42",
                b"malformed identity",
                "text/plain",
                synthetic_fixture=True,
                retrieval_status="SYNTHETIC_TEST_ONLY",
                document_identity={
                    "source_id": "SYNTHETIC-FIXTURE",
                    "canonical_locator": "https://fixture.invalid/law/42",
                    "stable_document_key": "LAW-42",
                },
            )
        self.assertEqual(malformed.exception.code, "SOURCE_DOCUMENT_IDENTITY_INVALID")
        baseline = self.qualified_snapshot(
            case_id,
            key="LAW-42",
            url="https://qavanin.ir/Law/TreeText/?IDS=42",
            text=b"baseline",
        )
        watch = self.service.register_source_watch(case_id, baseline.record_id, "LAW-42")["watch"]
        candidate = self.qualified_snapshot(
            case_id,
            key="LAW-99",
            url="https://qavanin.ir/Law/TreeText/?IDS=99",
            text=b"candidate",
        )

        with self.assertRaises(ValidationError) as caught:
            self.service.observe_source_snapshot(case_id, watch["record_id"], candidate.record_id, "LAW-42")
        self.assertEqual(caught.exception.code, "SOURCE_DOCUMENT_IDENTITY_MISMATCH")

    def test_p0_equal_bytes_on_another_document_cannot_borrow_freshness(self) -> None:
        case_id = self.create_case()
        baseline = self.qualified_snapshot(
            case_id,
            key="LAW-42",
            url="https://qavanin.ir/Law/TreeText/?IDS=42",
            text=b"same bytes",
        )
        other_document = self.qualified_snapshot(
            case_id,
            key="LAW-99",
            url="https://qavanin.ir/Law/TreeText/?IDS=99",
            text=b"same bytes",
        )
        self.service.register_source_watch(case_id, baseline.record_id, "LAW-42")

        self.assertIsNone(current_freshness_binding(self.service.repository, case_id, other_document.record_id))

    def test_current_law_outputs_expose_exact_evidence_sla_and_blockers(self) -> None:
        case_id = self.create_case()
        snapshot = self.qualified_snapshot(
            case_id,
            key="LAW-42",
            url="https://qavanin.ir/Law/TreeText/?IDS=42",
            text=b"current evidence",
        )
        self.service.repository.create_record(
            case_id,
            RecordType.DRAFT,
            {"kind": "ADVISORY_DRAFT", "text": "evidence-bound advice"},
            {"source": "regression"},
            dependencies=[(snapshot.record_id, "SNAPSHOT->DRAFT")],
        )
        self.service.register_source_watch(case_id, snapshot.record_id, "LAW-42")
        draft = self.service.get_current_draft(case_id)
        self.assertIsNotNone(draft)
        contract = draft["current_law_output_contract"]  # type: ignore[index]
        self.assertTrue(contract["may_claim_current_law"])
        self.assertIsNotNone(contract["as_of"])
        source = contract["sources"][0]
        self.assertEqual(source["active_snapshot_id"], snapshot.record_id)
        self.assertEqual(source["active_content_sha256"], snapshot.payload["content_sha256"])
        self.assertEqual(source["source_role"], "OFFICIAL_PRIMARY_SOURCE")
        self.assertIsNotNone(source["freshness_sla"])
        self.assertIsNone(source["blocker"])


class FoundationalP1RegressionTests(CorrectiveTestCase):
    """Defined before P1 implementation; P1 acceptance stays gated by P0 closure."""

    def test_p1_duplicate_watch_registration_is_idempotent_and_cycle_free(self) -> None:
        case_id = self.create_case()
        snapshot = self.qualified_snapshot(
            case_id,
            key="LAW-42",
            url="https://qavanin.ir/Law/TreeText/?IDS=42",
            text=b"law forty two",
        )
        self.service.repository.create_record(
            case_id,
            RecordType.DRAFT,
            {"kind": "ADVISORY_DRAFT", "text": "bound advice"},
            {"source": "regression"},
            dependencies=[(snapshot.record_id, "SNAPSHOT->DRAFT")],
        )

        first = self.service.register_source_watch(case_id, snapshot.record_id, "LAW-42")
        second = self.service.register_source_watch(case_id, snapshot.record_id, "LAW-42")

        self.assertEqual(first["watch"]["record_id"], second["watch"]["record_id"])
        self.assertTrue(second["idempotent_reuse"])
        watches = self.service.repository.list_records(case_id, RecordType.SOURCE_WATCH)
        self.assertEqual(len(watches), 1)
        watch_id = watches[0].record_id
        dependencies = self.service.repository.list_dependencies(case_id)
        self.assertFalse(any(row["parent_id"] == watch_id and row["child_id"] == watch_id for row in dependencies))
        self.assertFalse(
            any(
                row["parent_type"] == RecordType.SOURCE_WATCH.value
                and row["child_type"] == RecordType.SOURCE_WATCH.value
                for row in dependencies
            )
        )

    def test_p1_observation_failure_rolls_back_bindings_watch_and_invalidation(self) -> None:
        case_id = self.create_case()
        baseline = self.qualified_snapshot(
            case_id,
            key="LAW-42",
            url="https://qavanin.ir/Law/TreeText/?IDS=42",
            text=b"baseline",
        )
        draft = self.service.repository.create_record(
            case_id,
            RecordType.DRAFT,
            {"kind": "ADVISORY_DRAFT", "text": "must remain after rolled-back crash"},
            {"source": "regression"},
            dependencies=[(baseline.record_id, "SNAPSHOT->DRAFT")],
        )
        watch = self.service.register_source_watch(case_id, baseline.record_id, "LAW-42")["watch"]
        candidate = self.qualified_snapshot(
            case_id,
            key="LAW-42",
            url="https://qavanin.ir/Law/TreeText/?IDS=42",
            text=b"changed",
        )
        dependencies_before = self.service.repository.list_dependencies(case_id)
        original_insert = self.service.repository._insert_record_row

        def injected_failure(connection, **kwargs):  # type: ignore[no-untyped-def]
            if kwargs.get("record_type") is RecordType.SOURCE_CHANGE:
                raise RuntimeError("injected source-change write failure")
            return original_insert(connection, **kwargs)

        self.service.repository._insert_record_row = injected_failure  # type: ignore[method-assign]
        try:
            with self.assertRaisesRegex(RuntimeError, "injected source-change"):
                self.service.observe_source_snapshot(case_id, watch["record_id"], candidate.record_id, "LAW-42")
        finally:
            self.service.repository._insert_record_row = original_insert  # type: ignore[method-assign]

        unchanged_watch = self.service.repository.get_record(case_id, watch["record_id"])
        self.assertEqual(unchanged_watch.version, watch["version"])
        self.assertEqual(unchanged_watch.state, RecordState.CURRENT)
        self.assertEqual(self.service.repository.get_record(case_id, draft.record_id).state, RecordState.CURRENT)
        self.assertEqual(self.service.repository.list_records(case_id, RecordType.SOURCE_CHANGE), [])
        self.assertEqual(self.service.repository.list_dependencies(case_id), dependencies_before)

    def test_p1_source_authority_and_citator_emit_strict_core_contracts(self) -> None:
        case_id = self.create_case()
        snapshot_data = self.service.sources.store_snapshot(
            case_id,
            "SYNTHETIC-FIXTURE",
            "https://fixture.invalid/law/42",
            b"contract projection",
            "text/plain",
            synthetic_fixture=True,
            retrieval_status="SYNTHETIC_TEST_ONLY",
            rendition_manifest=complete_manifest(),
            document_identity={
                "schema_version": 1,
                "source_id": "SYNTHETIC-FIXTURE",
                "canonical_locator": "https://fixture.invalid/law/42",
                "stable_document_key": "LAW-42",
                "publication_key": "SYNTHETIC-PUBLICATION",
                "issue_key": "LAW-42",
                "span_key": "FULL-DOCUMENT",
            },
        )
        snapshot = self.service.repository.get_record(case_id, str(snapshot_data["record_id"]))
        self.assertEqual(
            self.service.core.validate_contract("source-snapshot", snapshot.payload["core_contract"]),
            snapshot.payload["core_contract"],
        )
        question = self.service.repository.create_record(
            case_id,
            RecordType.LEGAL_QUESTION,
            {"question": "synthetic contract question"},
            {"source": "regression"},
        )
        mapped = self.invoke(
            "map_authority_to_claim",
            case_id,
            {
                "snapshot_id": snapshot.record_id,
                "claim_id": question.record_id,
                "authority_class": "statute",
                "supporting_span": "article 42",
                "relationship": "SUPPORTING",
            },
        )
        self.assertTrue(mapped.ok, mapped.error)
        authority_id = mapped.result["authority"]["record_id"]
        authority = self.service.repository.get_record(case_id, authority_id)
        self.assertEqual(
            self.service.core.validate_contract("authority", authority.payload["core_contract"]),
            authority.payload["core_contract"],
        )
        citator = self.service.citator.evaluate(
            case_id,
            snapshot.record_id,
            authority_id=authority.record_id,
            as_of_date="2026-08-21",
            event_date_fit=True,
            procedural_date_fit=True,
            jurisdiction_fit=True,
            span_supportive=True,
            amendment_status="verified_current",
            historical=False,
        )
        self.assertEqual(
            self.service.core.validate_contract("citator-result", citator["payload"]["core_contract"]),
            citator["payload"]["core_contract"],
        )

    def test_p1_environment_source_id_alone_cannot_qualify_adapter(self) -> None:
        isolated_root = self.data_root / "qualification-negative"
        config = replace(
            make_config(isolated_root),
            runtime_verified_source_ids=("SA-NAT-QAVANIN",),
        )
        service = LegalAgentService(config)
        status = service.sources.adapter_status("SA-NAT-QAVANIN")
        self.assertEqual(status.runtime_access, "PENDING")
        self.assertEqual(status.qualification_status, "PENDING_NO_PINNED_ACCEPTANCE_ARTIFACT")

    def test_p1_exact_expiring_hash_pinned_acceptance_artifact_can_qualify_structure(self) -> None:
        isolated_root = self.data_root / "qualification-positive"
        qualification_root = isolated_root / "acceptance-artifacts"
        qualification_root.mkdir(parents=True)
        artifact_id = "AQ-QAVANIN-REGRESSION-001"
        capabilities = {
            "public_access": True,
            "document_retrieval": True,
            "search_semantics": True,
            "historical_behavior": True,
            "rendition_completeness": True,
            "negative_inference_controls": True,
            "adversarial_tests": True,
            "terms_and_robots_review": True,
            "rate_limit_review": True,
            "redirect_identity_tests": True,
        }
        artifact = {
            "schema_version": 1,
            "contract_id": "PINNED-QUALIFICATION-v1",
            "artifact_id": artifact_id,
            "source_id": "SA-NAT-QAVANIN",
            "qualification_status": "APPROVED",
            "qualified_at": iso_at(timedelta(days=-1)),
            "expires_at": iso_at(timedelta(days=30)),
            "legal_core_hash": "2db96ab460d14944b1f05e4c07e4290a1fe62bc36d8d559a1ef07254b1ad2053",
            "official_host": "qavanin.ir",
            "integrity_method": "SHA256_OUT_OF_BAND_PIN",
            "capabilities": capabilities,
            "independent_review": {
                "status": "PASS",
                "reviewer_provenance": "isolated regression verifier",
                "independence_boundary": "synthetic structure-only fixture; no live source claim",
                "evidence_sha256": "0" * 64,
            },
        }
        encoded = json.dumps(artifact, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        artifact_path = Path(qualification_root) / f"{artifact_id}.json"
        artifact_path.write_bytes(encoded)
        digest = hashlib.sha256(encoded).hexdigest()
        config = replace(
            make_config(isolated_root),
            adapter_qualification_root=qualification_root,
            adapter_qualification_references=(("SA-NAT-QAVANIN", artifact_id, digest),),
        )
        service = LegalAgentService(config)
        status = service.sources.adapter_status("SA-NAT-QAVANIN")
        self.assertEqual(status.runtime_access, "VERIFIED")
        self.assertEqual(status.qualification_artifact_id, artifact_id)
        self.assertEqual(status.qualification_artifact_sha256, digest)

    def test_p1_runtime_contract_baseline_and_core_versions_are_explicitly_separate(self) -> None:
        verification = self.service.verify()
        self.assertEqual(verification["runtime_version"], "0.3.0-rc2")
        self.assertEqual(RUNTIME_VERSION, "0.3.0-rc2")
        self.assertEqual(
            verification["version_boundaries"],
            {
                "baseline_runtime_version": "0.3.0-rc1",
                "source_freshness_contract_version": "0.3.0-rc2",
                "tool_contract_baseline_version": "0.2.0-rc1",
                "legal_core_version": "2.0.0-rc2",
            },
        )
        registry = export_tool_registry()
        self.assertEqual(registry["runtime_version"], "0.3.0-rc2")
        self.assertEqual(registry["tool_contract_baseline_version"], "0.2.0-rc1")
        project = tomllib.loads((Path(__file__).resolve().parents[2] / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(project["project"]["version"], "0.3.0rc2")
