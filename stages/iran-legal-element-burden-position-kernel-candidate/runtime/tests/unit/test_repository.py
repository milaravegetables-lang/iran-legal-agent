from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from iran_legal_agent.errors import ConflictError, ScopeDeniedError, ValidationError
from iran_legal_agent.models import CaseCreateRequest, RecordState, RecordType
from iran_legal_agent.repository import CaseRepository

from tests.support import RUNTIME_ROOT, RuntimeTestCase


class RepositoryTests(RuntimeTestCase):
    def test_case_creation_has_case_record(self) -> None:
        case_id = self.create_case()
        case_record = self.service.repository.get_record(case_id, case_id)
        self.assertEqual(case_record.record_type, RecordType.CASE)
        self.assertEqual(case_record.version, 1)

    def test_case_metadata_versions(self) -> None:
        case_id = self.create_case()
        updated = self.service.repository.update_case_metadata(case_id, {"priority": "high"}, {"source": "test"}, 1)
        self.assertEqual(updated.version, 2)
        self.assertEqual(self.service.repository.get_record(case_id, case_id).version, 2)

    def test_optimistic_version_conflict(self) -> None:
        case_id = self.create_case()
        self.service.repository.update_case_metadata(case_id, {"a": 1}, {"source": "test"}, 1)
        with self.assertRaises(ConflictError):
            self.service.repository.update_case_metadata(case_id, {"b": 2}, {"source": "test"}, 1)

    def test_cross_case_read_denied(self) -> None:
        first = self.create_case("first")
        second = self.create_case("second")
        record = self.service.repository.create_record(first, RecordType.FACT, {"text": "private"}, {"source": "test"})
        with self.assertRaises(ScopeDeniedError):
            self.service.repository.get_record(second, record.record_id)

    def test_branch_invalidation_not_whole_case(self) -> None:
        case_id = self.create_case()
        upstream = self.service.repository.create_record(case_id, RecordType.EVIDENCE, {"name": "A"}, {"source": "test"})
        dependent = self.service.repository.create_record(case_id, RecordType.FACT, {"text": "depends"}, {"source": "test"}, dependencies=[(upstream.record_id, "EVIDENCE->FACT")])
        unrelated = self.service.repository.create_record(case_id, RecordType.FACT, {"text": "unrelated"}, {"source": "test"})
        self.service.repository.update_record(case_id, upstream.record_id, {"name": "B"}, {"source": "test"})
        self.assertEqual(self.service.repository.get_record(case_id, dependent.record_id).state, RecordState.STALE)
        self.assertEqual(self.service.repository.get_record(case_id, unrelated.record_id).state, RecordState.CURRENT)

    def test_dependency_cycle_denied(self) -> None:
        case_id = self.create_case()
        first = self.service.repository.create_record(case_id, RecordType.FACT, {"v": 1}, {"source": "test"})
        second = self.service.repository.create_record(case_id, RecordType.FACT, {"v": 2}, {"source": "test"}, dependencies=[(first.record_id, "A->B")])
        with self.assertRaises(ValidationError):
            self.service.repository.add_dependency(case_id, second.record_id, first.record_id, "B->A")

    def test_batch_is_atomic_on_invalid_dependency(self) -> None:
        case_id = self.create_case()
        before = len(self.service.repository.list_records(case_id))
        with self.assertRaises(ScopeDeniedError):
            self.service.repository.create_record_batch(
                case_id,
                [
                    {"record_id": "fact_batch_a", "record_type": RecordType.FACT, "payload": {}, "provenance": {}, "dependencies": []},
                    {"record_id": "fact_batch_b", "record_type": RecordType.FACT, "payload": {}, "provenance": {}, "dependencies": [("missing", "X")]} ,
                ],
            )
        self.assertEqual(len(self.service.repository.list_records(case_id)), before)

    def test_idempotency_payload_mismatch_denied(self) -> None:
        repo = self.service.repository
        repo.put_idempotent("scope", "key-0001", "hash-a", {"ok": True})
        self.assertEqual(repo.get_idempotent("scope", "key-0001", "hash-a"), {"ok": True})
        with self.assertRaises(ConflictError):
            repo.get_idempotent("scope", "key-0001", "hash-b")

    def test_backup_and_integrity(self) -> None:
        self.create_case()
        destination = self.data_root / "backups" / "backup.sqlite3"
        self.service.repository.backup(destination)
        self.assertTrue(destination.is_file())
        self.assertEqual(self.service.repository.integrity_check()["integrity_check"], "ok")

    def test_name_does_not_merge_entity(self) -> None:
        case_id = self.create_case()
        args = {"display_name": "Same Name", "attributes": {}, "role": "witness", "event_id": None, "provenance": {"source": "test"}}
        one = self.invoke("link_entity", case_id, args)
        two = self.invoke("link_entity", case_id, args)
        self.assertNotEqual(one.result["entity"]["record_id"], two.result["entity"]["record_id"])

    def test_all_required_record_types_are_constructible(self) -> None:
        case_id = self.create_case()
        excluded = {RecordType.CASE}
        for record_type in RecordType:
            if record_type in excluded:
                continue
            with self.subTest(record_type=record_type.value):
                record = self.service.repository.create_record(case_id, record_type, {"synthetic": True}, {"source": "test"})
                self.assertEqual(record.record_type, record_type)
