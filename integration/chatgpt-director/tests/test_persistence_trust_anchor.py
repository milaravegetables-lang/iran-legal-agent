import hashlib
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
import sys
sys.path.insert(0, str(DIRECTOR_DIR))

from case_archive import CaseArchive
from case_ingest import PROTOCOL
from matter_topology import PROTOCOL as TOPOLOGY_PROTOCOL
from durable_mutation import DurableMutationStore
from persistence_trust_anchor import IngestDurabilityPolicy, PersistenceTrustError



def synthetic_topology(title: str):
    return {
        "protocol": TOPOLOGY_PROTOCOL,
        "matter": {"mode": "NEW", "new_matter": {"title": title, "aliases": []}},
        "proceeding": {"mode": "NEW", "new_proceeding": {
            "proceeding_type": "CIVIL", "title": title + " proceeding", "status": "OPEN",
            "external_case_numbers": [], "relations": [], "trigger_document_refs": [],
            "participants": [{"entity": {"mode": "NEW", "new_entity": {
                "entity_type": "PERSON", "canonical_name": title + " PERSON", "aliases": []}},
                "role_code": "PLAINTIFF", "role_label": "synthetic role"}]}}}

def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PersistenceTrustAnchorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()
    def _archive_decision(self, name="anchor.txt"):
        case_root = self.base / "cases"
        archive = CaseArchive(ROOT, case_root)
        made = archive.create("TRUST ANCHOR SYNTHETIC CASE")
        raw = archive.inbox_root / name
        raw.write_bytes(b"trust anchor evidence")
        snap = archive.capture_inbox_file(name)
        archive.observe_snapshot(snap["snapshot_id"])
        decision = {
            "protocol": PROTOCOL,
            "source_relative_path": name,
            "snapshot_id": snap["snapshot_id"],
            "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "EXISTING_CASE",
            "reason": "Synthetic trust-anchor regression.",
            "case_id": made["case_id"],
            "topology": synthetic_topology("TRUST ANCHOR SYNTHETIC MATTER"),
            "document_category": "EVIDENCE_DOCUMENT",
            "document_title": "Trust anchor evidence",
            "statements": [],
        }
        return archive, decision

    def test_receipt_downgrade_survives_journal_deletion(self):
        archive, decision = self._archive_decision()
        result = archive.commit_ingest(decision)
        store = json.loads(archive.ingest_receipts_path.read_text(encoding="utf-8"))
        row = next(x for x in store["receipts"] if x["ingest_id"] == result["ingest_id"])
        row.pop("durable_transaction_id", None)
        row.pop("durable_ingest_version", None)
        archive.ingest_receipts_path.write_text(json.dumps(store), encoding="utf-8")
        tx_path = archive.root / ".durable-mutations" / "transactions" / (result["durable_transaction_id"] + ".json")
        tx_path.unlink()
        with self.assertRaisesRegex(RuntimeError, "DURABLE_INGEST_RECEIPT_DOWNGRADE_DETECTED"):
            archive.commit_ingest(decision)

    def test_control_root_swap_during_journal_create_is_blocked(self):
        control = self.base / "control"
        managed = self.base / "managed"
        sources = self.base / "sources"
        managed.mkdir(); sources.mkdir()
        source = sources / "source.bin"
        source.write_bytes(b"root anchor bytes")
        store = DurableMutationStore(control, {"managed": managed}, {"source": sources}, recover_on_init=False)
        moved = self.base / "control-moved"
        attempts = []
        real_create = store._atomic_json_create

        def hostile_create(path, data, label):
            try:
                control.rename(moved)
                attempts.append("SWAPPED")
                control.mkdir()
            except OSError:
                attempts.append("BLOCKED")
            return real_create(path, data, label)

        with mock.patch.object(store, "_atomic_json_create", side_effect=hostile_create):
            store.plan_file("TX-ANCHOR", {"r": 1}, {"c": 1}, source_path=source,
                            expected_sha256=sha(source), expected_size=source.stat().st_size,
                            destination_relative_path="docs/file.bin", managed_root="managed")
        self.assertEqual(attempts, ["BLOCKED"])
        self.assertTrue((control / "transactions" / "TX-ANCHOR.json").is_file())

    def test_policy_change_after_start_fails_closed(self):
        receipts = self.base / "INGEST-RECEIPTS.json"
        receipts.write_text(json.dumps({"schema_version": 1, "receipts": []}), encoding="utf-8")
        policy = IngestDurabilityPolicy(self.base, receipts, self.base / ".durable-mutations")
        data = json.loads(policy.path.read_text(encoding="utf-8"))
        data["legacy_committed_ingest_ids"] = ["INGEST-TAMPER"]
        policy.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(PersistenceTrustError, "POLICY_CHANGED"):
            policy.is_legacy_allowed("INGEST-TAMPER")

    def test_missing_policy_with_durable_history_fails_closed(self):
        receipts = self.base / "INGEST-RECEIPTS.json"
        receipts.write_text(json.dumps({"schema_version": 1, "receipts": []}), encoding="utf-8")
        tx_root = self.base / ".durable-mutations" / "transactions"
        tx_root.mkdir(parents=True)
        (tx_root / "TX-OLD.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(PersistenceTrustError, "POLICY_MISSING_WITH_DURABLE_HISTORY"):
            IngestDurabilityPolicy(self.base, receipts, self.base / ".durable-mutations")

    def test_genuine_legacy_receipt_is_allowlisted_once(self):
        receipts = self.base / "INGEST-RECEIPTS.json"
        receipts.write_text(json.dumps({"schema_version": 1, "receipts": [
            {"ingest_id": "INGEST-LEGACY", "state": "COMMITTED", "disposition": "EXISTING_CASE"}
        ]}), encoding="utf-8")
        policy = IngestDurabilityPolicy(self.base, receipts, self.base / ".durable-mutations")
        self.assertTrue(policy.is_legacy_allowed("INGEST-LEGACY"))
        self.assertFalse(policy.is_legacy_allowed("INGEST-NEW"))


# Compatibility: non-categorized committed receipts never require durable document state.
def _non_categorized_committed_replay(self):
    archive, original = self._archive_decision("unresolved.txt")
    decision = {
        "protocol": original["protocol"],
        "source_relative_path": original["source_relative_path"],
        "snapshot_id": original["snapshot_id"],
        "snapshot_sha256": original["snapshot_sha256"],
        "disposition": "UNRESOLVED",
        "reason": "Synthetic unresolved replay compatibility.",
    }
    first = archive.commit_ingest(decision)
    second = archive.commit_ingest(decision)
    self.assertFalse(first["deduplicated"])
    self.assertTrue(second["deduplicated"])
    self.assertIsNone(second.get("durable_transaction_id"))

PersistenceTrustAnchorTests.test_non_categorized_committed_replay_remains_compatible = _non_categorized_committed_replay

# A deleted trust policy cannot silently recreate legacy status once its receipt-store witness exists.
def _policy_deletion_with_deleted_journal_fails_restart(self):
    archive, decision = self._archive_decision("policy-delete.txt")
    result = archive.commit_ingest(decision)
    store = json.loads(archive.ingest_receipts_path.read_text(encoding="utf-8"))
    row = next(x for x in store["receipts"] if x["ingest_id"] == result["ingest_id"])
    row.pop("durable_transaction_id", None)
    row.pop("durable_ingest_version", None)
    archive.ingest_receipts_path.write_text(json.dumps(store), encoding="utf-8")
    tx_path = archive.root / ".durable-mutations" / "transactions" / (result["durable_transaction_id"] + ".json")
    tx_path.unlink()
    archive._durability_policy.path.unlink()
    with self.assertRaisesRegex(PersistenceTrustError, "POLICY_MISSING_WITH_(WITNESS|EXTERNAL_ANCHOR)"):
        CaseArchive(ROOT, archive.root)

PersistenceTrustAnchorTests.test_policy_deletion_with_deleted_journal_fails_restart = _policy_deletion_with_deleted_journal_fails_restart


if __name__ == "__main__":
    unittest.main()


# CS1: deleting every case-local marker still cannot erase the external trust boundary.
def _cs1_all_case_local_anchors_deleted_still_fail(self):
    archive, decision = self._archive_decision("all-local-delete.txt")
    result = archive.commit_ingest(decision)
    store = json.loads(archive.ingest_receipts_path.read_text(encoding="utf-8"))
    row = next(x for x in store["receipts"] if x["ingest_id"] == result["ingest_id"])
    row.pop("durable_transaction_id", None); row.pop("durable_ingest_version", None)
    store.pop("durability_policy_version", None); store.pop("durability_policy_sha256", None)
    archive.ingest_receipts_path.write_text(json.dumps(store), encoding="utf-8")
    (archive.root / ".durable-mutations" / "transactions" / (result["durable_transaction_id"] + ".json")).unlink()
    archive._durability_policy.path.unlink()
    self.assertFalse(archive._durability_policy.anchor_path.is_relative_to(archive.root))
    with self.assertRaisesRegex(PersistenceTrustError, "POLICY_MISSING_WITH_EXTERNAL_ANCHOR"):
        CaseArchive(ROOT, archive.root)

# CS1: the external anchor is authoritative and may not disappear silently.
def _cs1_external_anchor_deletion_fails_closed(self):
    archive, _ = self._archive_decision("external-anchor-delete.txt")
    archive._durability_policy.anchor_path.unlink()
    with self.assertRaisesRegex(PersistenceTrustError, "EXTERNAL_ANCHOR_MISSING"):
        CaseArchive(ROOT, archive.root)

PersistenceTrustAnchorTests.test_cs1_all_case_local_anchors_deleted_still_fail = _cs1_all_case_local_anchors_deleted_still_fail
PersistenceTrustAnchorTests.test_cs1_external_anchor_deletion_fails_closed = _cs1_external_anchor_deletion_fails_closed

# CS1: a copied live vault is not a relocation and must not share one trust identity.
def _cs1_live_vault_clone_is_rejected(self):
    import shutil
    source_root = self.base / "clone-a" / "cases"
    source = CaseArchive(ROOT, source_root)
    clone_root = self.base / "clone-b" / "cases"
    clone_root.parent.mkdir(parents=True)
    shutil.copytree(source_root, clone_root)
    with self.assertRaisesRegex(PersistenceTrustError, "ARCHIVE_CLONE_DETECTED"):
        CaseArchive(ROOT, clone_root)

PersistenceTrustAnchorTests.test_cs1_live_vault_clone_is_rejected = _cs1_live_vault_clone_is_rejected
