from __future__ import annotations

import hashlib

from iran_legal_agent.citator import CitatorEngine
from iran_legal_agent.errors import ValidationError
from iran_legal_agent.models import RecordState, RecordType
from iran_legal_agent.repository import now_iso

from tests.support import RuntimeTestCase


def complete_manifest(note: str = "synthetic test") -> dict[str, object]:
    return {
        "complete": True,
        "expected_units": 1,
        "rendered_units": 1,
        "attachments_complete": True,
        "tables_complete": True,
        "annexes_complete": True,
        "footnotes_complete": True,
        "images_complete": True,
        "missing_material_regions": [],
        "ocr_gaps": [],
        "notes": note,
    }


class SourceFreshnessTests(RuntimeTestCase):
    def snapshot(
        self,
        case_id: str,
        text: str,
        *,
        source_id: str = "SYNTHETIC-FIXTURE",
        complete: bool = True,
        qualified: bool = True,
    ) -> dict[str, object]:
        identity = {
            "schema_version": 1,
            "source_id": source_id,
            "canonical_locator": "https://fixture.invalid/law/42",
            "stable_document_key": "LAW-42",
            "publication_key": "SYNTHETIC-PUBLICATION",
            "issue_key": "LAW-42",
            "span_key": "FULL-DOCUMENT",
        }
        if qualified:
            record = self.service.repository.create_record(
                case_id,
                RecordType.SOURCE_SNAPSHOT,
                {
                    "source_id": source_id,
                    "source_url": "https://fixture.invalid/law/42",
                    "retrieved_at": now_iso(),
                    "content_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    "content_type": "text/plain; charset=utf-8",
                    "synthetic_fixture": False,
                    "document_identity": identity,
                    "rendition_complete": complete,
                    "rendition_manifest": {**complete_manifest(), "status": "COMPLETE"} if complete else {},
                    "adapter_verification": {
                        "official_identity": "VERIFIED",
                        "runtime_access": "VERIFIED",
                        "public_access": "VERIFIED_BY_PINNED_QUALIFICATION",
                        "document_retrieval": "VERIFIED_BY_PINNED_QUALIFICATION",
                        "historical_access": "PENDING",
                    },
                },
                {"source": "qualified-test-fixture"},
            )
            return record.model_dump(mode="json")
        return self.service.sources.store_snapshot(
            case_id,
            source_id,
            "https://fixture.invalid/law/42",
            text.encode("utf-8"),
            "text/plain; charset=utf-8",
            synthetic_fixture=True,
            retrieval_status="SYNTHETIC_TEST_ONLY",
            rendition_manifest=complete_manifest() if complete else None,
            document_identity=identity,
        )

    def test_watch_is_pending_when_the_source_adapter_is_not_qualified(self) -> None:
        case_id = self.create_case()
        snapshot = self.snapshot(case_id, "version one", qualified=False)
        result = self.service.register_source_watch(case_id, str(snapshot["record_id"]), "LAW-42")
        watch = result["watch"]
        self.assertEqual(watch["status"], "PENDING_ADAPTER_QUALIFICATION")
        self.assertEqual(watch["state"], RecordState.PENDING.value)
        self.assertFalse(result["runtime_network_fetch_enabled"])
        self.assertFalse(result["automatic_legal_effect_promotion"])
        status = self.service.get_source_freshness(case_id)
        self.assertEqual(status["watches"][0]["projected_status"], "PENDING_ADAPTER_QUALIFICATION")
        self.assertFalse(status["watches"][0]["may_support_current_law"])

    def test_changed_snapshot_stales_bound_case_artifacts_and_requires_review(self) -> None:
        case_id = self.create_case()
        baseline = self.snapshot(case_id, "version one")
        draft = self.service.repository.create_record(
            case_id,
            RecordType.DRAFT,
            {"kind": "ADVISORY_DRAFT", "text": "old qualified advice"},
            {"source": "test"},
            dependencies=[(str(baseline["record_id"]), "SNAPSHOT->DRAFT")],
        )
        registered = self.service.register_source_watch(case_id, str(baseline["record_id"]), "LAW-42")
        watch_id = registered["watch"]["record_id"]
        candidate = self.snapshot(case_id, "version two")
        result = self.service.observe_source_snapshot(case_id, watch_id, str(candidate["record_id"]), "LAW-42")
        self.assertTrue(result["change_detected"])
        self.assertIn(draft.record_id, result["invalidated_record_ids"])
        self.assertEqual(self.service.repository.get_record(case_id, draft.record_id).state, RecordState.STALE)
        self.assertEqual(result["watch"]["status"], "CHANGE_DETECTED_REVIEW_REQUIRED")
        change = result["source_change"]
        self.assertEqual(change["record_type"], RecordType.SOURCE_CHANGE.value)
        self.assertEqual(change["status"], "CHANGE_DETECTED_REVIEW_REQUIRED")
        self.assertFalse(change["payload"]["automatic_promotion"])

    def test_identical_snapshot_is_a_recorded_no_change_and_does_not_stale_dependents(self) -> None:
        case_id = self.create_case()
        baseline = self.snapshot(case_id, "same bytes")
        draft = self.service.repository.create_record(
            case_id,
            RecordType.DRAFT,
            {"kind": "ADVISORY_DRAFT", "text": "qualified advisory"},
            {"source": "test"},
            dependencies=[(str(baseline["record_id"]), "SNAPSHOT->DRAFT")],
        )
        watch = self.service.register_source_watch(case_id, str(baseline["record_id"]), "LAW-42")["watch"]
        candidate = self.snapshot(case_id, "same bytes")
        result = self.service.observe_source_snapshot(case_id, watch["record_id"], str(candidate["record_id"]), "LAW-42")
        self.assertFalse(result["change_detected"])
        self.assertEqual(result["source_change"]["status"], "NO_CONTENT_CHANGE")
        self.assertEqual(self.service.repository.get_record(case_id, draft.record_id).state, RecordState.CURRENT)

    def test_incomplete_changed_candidate_blocks_the_change_and_stales_dependents(self) -> None:
        case_id = self.create_case()
        baseline = self.snapshot(case_id, "version one")
        draft = self.service.repository.create_record(
            case_id,
            RecordType.DRAFT,
            {"kind": "ADVISORY_DRAFT", "text": "do not reuse"},
            {"source": "test"},
            dependencies=[(str(baseline["record_id"]), "SNAPSHOT->DRAFT")],
        )
        watch = self.service.register_source_watch(case_id, str(baseline["record_id"]), "LAW-42")["watch"]
        candidate = self.snapshot(case_id, "version two", complete=False)
        result = self.service.observe_source_snapshot(case_id, watch["record_id"], str(candidate["record_id"]), "LAW-42")
        self.assertTrue(result["change_detected"])
        self.assertEqual(result["source_change"]["state"], RecordState.BLOCKED.value)
        self.assertEqual(result["source_change"]["status"], "INCOMPLETE_RENDERING")
        self.assertEqual(self.service.repository.get_record(case_id, draft.record_id).state, RecordState.STALE)

    def test_candidate_cannot_switch_document_key_or_source_adapter(self) -> None:
        case_id = self.create_case()
        baseline = self.snapshot(case_id, "version one")
        watch = self.service.register_source_watch(case_id, str(baseline["record_id"]), "LAW-42")["watch"]
        candidate = self.snapshot(case_id, "version two", source_id="SYNTHETIC-OTHER")
        with self.assertRaises(ValidationError) as key_error:
            self.service.observe_source_snapshot(case_id, watch["record_id"], str(candidate["record_id"]), "WRONG-KEY")
        self.assertIn("SOURCE_DOCUMENT_KEY_MISMATCH", str(key_error.exception))
        with self.assertRaises(ValidationError) as source_error:
            self.service.observe_source_snapshot(case_id, watch["record_id"], str(candidate["record_id"]), "LAW-42")
        self.assertIn("SOURCE_ADAPTER_MISMATCH", str(source_error.exception))

    def test_valid_current_citator_needs_a_current_freshness_watch(self) -> None:
        case_id = self.create_case()
        snapshot = self.service.repository.create_record(
            case_id,
            RecordType.SOURCE_SNAPSHOT,
            {
                "source_id": "SA-NAT-QAVANIN",
                "source_url": "https://qavanin.ir/Law/TreeText/?IDS=42",
                "retrieved_at": now_iso(),
                "content_sha256": hashlib.sha256(b"verified test text").hexdigest(),
                "content_type": "text/plain",
                "synthetic_fixture": False,
                "rendition_complete": True,
                "rendition_manifest": {**complete_manifest("verified test"), "status": "COMPLETE"},
                "adapter_verification": {
                    "official_identity": "VERIFIED",
                    "runtime_access": "VERIFIED",
                    "public_access": "VERIFIED_BY_SUCCESSFUL_RETRIEVAL",
                    "document_retrieval": "VERIFIED_BY_SUCCESSFUL_RETRIEVAL",
                    "historical_access": "PENDING",
                },
                "document_identity": {
                    "schema_version": 1,
                    "source_id": "SA-NAT-QAVANIN",
                    "canonical_locator": "https://qavanin.ir/Law/TreeText/?IDS=42",
                    "stable_document_key": "LAW-42",
                    "publication_key": "QAVANIN",
                    "issue_key": "LAW-42",
                    "span_key": "FULL-DOCUMENT",
                },
            },
            {"source": "test-only-verified-snapshot"},
        )
        facts = {
            "as_of_date": "2026-08-21",
            "event_date_fit": True,
            "procedural_date_fit": True,
            "jurisdiction_fit": True,
            "span_supportive": True,
            "amendment_status": "verified_current",
            "historical": False,
        }
        authority = self.service.repository.create_record(
            case_id,
            RecordType.AUTHORITY,
            {
                "snapshot_id": snapshot.record_id,
                "claim_id": "claim_test_only",
                "relation_verification_status": "VERIFIED_BY_AUTHORIZED_REVIEW",
                "verified_citator_facts": facts,
            },
            {"source": "test"},
            dependencies=[(snapshot.record_id, "SNAPSHOT->AUTHORITY")],
        )
        before = self.service.citator.evaluate(case_id, snapshot.record_id, authority_id=authority.record_id, **facts)
        self.assertEqual(before["payload"]["citator_status"], "UNVERIFIED")
        self.service.register_source_watch(case_id, snapshot.record_id, "LAW-42")
        after = self.service.citator.evaluate(case_id, snapshot.record_id, authority_id=authority.record_id, **facts)
        self.assertEqual(after["payload"]["citator_status"], "VALID_CURRENT")
        self.assertTrue(after["payload"]["freshness_verified_for_current_use"])
