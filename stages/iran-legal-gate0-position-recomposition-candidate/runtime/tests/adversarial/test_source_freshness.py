from __future__ import annotations

from pathlib import Path

from iran_legal_agent.errors import ValidationError
from iran_legal_agent.models import RecordType

from tests.unit.test_source_freshness import complete_manifest
from tests.support import RuntimeTestCase


class SourceFreshnessAdversarialTests(RuntimeTestCase):
    def test_candidate_on_another_host_is_denied_even_with_the_same_source_id(self) -> None:
        case_id = self.create_case()
        baseline = self.service.sources.store_snapshot(
            case_id,
            "SYNTHETIC-FIXTURE",
            "https://fixture.invalid/law/42",
            b"baseline",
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
        watch = self.service.register_source_watch(case_id, baseline["record_id"], "LAW-42")["watch"]
        candidate = self.service.sources.store_snapshot(
            case_id,
            "SYNTHETIC-FIXTURE",
            "https://not-the-source.invalid/law/42",
            b"candidate",
            "text/plain",
            synthetic_fixture=True,
            retrieval_status="SYNTHETIC_TEST_ONLY",
            rendition_manifest=complete_manifest(),
            document_identity={
                "schema_version": 1,
                "source_id": "SYNTHETIC-FIXTURE",
                "canonical_locator": "https://not-the-source.invalid/law/42",
                "stable_document_key": "LAW-42",
                "publication_key": "SYNTHETIC-PUBLICATION",
                "issue_key": "LAW-42",
                "span_key": "FULL-DOCUMENT",
            },
        )
        with self.assertRaises(ValidationError) as caught:
            self.service.observe_source_snapshot(case_id, watch["record_id"], candidate["record_id"], "LAW-42")
        self.assertIn("SOURCE_ADAPTER_HOST_MISMATCH", str(caught.exception))

    def test_freshness_module_cannot_fetch_or_schedule_network_work(self) -> None:
        source = (Path(__file__).resolve().parents[2] / "src" / "iran_legal_agent" / "freshness.py").read_text(encoding="utf-8")
        forbidden = ("urllib.request", "requests.", "socket.", "subprocess.", "threading.Timer", "schedule.")
        self.assertFalse([needle for needle in forbidden if needle in source])

    def test_source_change_never_rewrites_a_prior_artifact_as_current(self) -> None:
        case_id = self.create_case()
        baseline = self.service.sources.store_fixture_snapshot(case_id, "one", rendition_complete=True)
        artifact = self.service.repository.create_record(
            case_id,
            RecordType.DRAFT,
            {"kind": "ADVISORY_DRAFT", "text": "prior conclusion"},
            {"source": "test"},
            dependencies=[(baseline["record_id"], "SNAPSHOT->DRAFT")],
        )
        watch = self.service.register_source_watch(case_id, baseline["record_id"], "LAW-42")["watch"]
        candidate = self.service.sources.store_fixture_snapshot(case_id, "two", rendition_complete=True)
        result = self.service.observe_source_snapshot(case_id, watch["record_id"], candidate["record_id"], "LAW-42")
        current = self.service.repository.get_record(case_id, artifact.record_id)
        self.assertEqual(current.state.value, "STALE")
        self.assertEqual(current.payload["text"], "prior conclusion")
        self.assertFalse(result["source_change"]["payload"]["automatic_conclusion_rewrite"])
