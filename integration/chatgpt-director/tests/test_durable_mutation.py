import hashlib
import json
import pathlib
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from durable_mutation import DurableMutationError, DurableMutationStore
from case_archive import CaseArchive
from case_ingest import PROTOCOL
from matter_topology import PROTOCOL as TOPOLOGY_PROTOCOL
from tests.test_case_archive_security_cs1 import make_dir_link, remove_dir_link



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


class DurableMutationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.control = self.base / "control"
        self.managed = self.base / "managed"
        self.sources = self.base / "sources"
        self.managed.mkdir()
        self.sources.mkdir()
        self.source = self.sources / "source.bin"
        self.source.write_bytes(b"authenticated durable bytes")
        self.digest = sha(self.source)
        self.size = self.source.stat().st_size
        self.links = []
        self.store = self._store()

    def tearDown(self):
        for link in reversed(self.links):
            try:
                remove_dir_link(link)
            except OSError:
                pass
        self.tmp.cleanup()

    def _store(self, recover=False):
        return DurableMutationStore(
            self.control,
            managed_roots={"managed": self.managed},
            source_roots={"source": self.sources},
            recover_on_init=recover,
        )

    def _plan(self, tx="TX-001", request=None, context=None, dest="docs/file.bin"):
        return self.store.plan_file(
            tx,
            request or {"request": "one"},
            context or {"context": "one"},
            source_path=self.source,
            expected_sha256=self.digest,
            expected_size=self.size,
            destination_relative_path=dest,
            managed_root="managed",
        )

    def test_before_journal_failure_creates_no_destination(self):
        destination = self.managed / "docs" / "file.bin"
        with mock.patch.object(self.store, "_write_record", side_effect=RuntimeError("INJECTED_BEFORE_JOURNAL")):
            with self.assertRaisesRegex(RuntimeError, "INJECTED_BEFORE_JOURNAL"):
                self._plan()
        self.assertFalse(destination.exists())
        self.assertEqual(list((self.control / "transactions").glob("TX-001.json")), [])

    def test_after_journal_before_copy_recovers_materialization(self):
        destination = self.managed / "docs" / "file.bin"
        self._plan()
        self.assertFalse(destination.exists())
        recovered = self._store(recover=True)
        self.assertTrue(destination.is_file())
        self.assertEqual(sha(destination), self.digest)
        self.assertEqual(recovered.get_transaction("TX-001")["state"], "MATERIALIZED")

    def test_request_and_context_mismatch_fail_closed(self):
        self._plan()
        with self.assertRaisesRegex(DurableMutationError, "REQUEST_MISMATCH"):
            self._plan(request={"request": "changed"})
        with self.assertRaisesRegex(DurableMutationError, "CONTEXT_MISMATCH"):
            self._plan(context={"context": "changed"})

    def test_destination_collision_fails_closed(self):
        self._plan()
        destination = self.managed / "docs" / "file.bin"
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b"conflicting bytes")
        with self.assertRaisesRegex(DurableMutationError, "DESTINATION_CONFLICT"):
            self.store.materialize("TX-001")
        self.assertEqual(destination.read_bytes(), b"conflicting bytes")

    def test_committed_replay_rehashes_and_rejects_tamper(self):
        self._plan()
        self.store.materialize("TX-001")
        self.store.commit("TX-001")
        destination = self.managed / "docs" / "file.bin"
        destination.write_bytes(b"tampered durable bytes")
        with self.assertRaisesRegex(DurableMutationError, "COMMITTED_EFFECT_TAMPERED"):
            self.store.verify_committed("TX-001")

    def test_path_escape_is_rejected_before_journal(self):
        with self.assertRaises((ValueError, DurableMutationError)):
            self._plan(dest="../escape.bin")
        self.assertFalse((self.base / "escape.bin").exists())
        self.assertEqual(list((self.control / "transactions").glob("*.json")), [])

    def test_destination_parent_reparse_is_rejected(self):
        external = self.base / "external-dest"
        external.mkdir()
        link = self.managed / "docs"
        make_dir_link(link, external)
        self.links.append(link)
        with self.assertRaisesRegex(DurableMutationError, "REPARSE_POINT"):
            self._plan()
        self.assertEqual(list(external.iterdir()), [])

    def test_destination_leaf_reparse_is_rejected(self):
        destination_parent = self.managed / "docs"
        destination_parent.mkdir()
        external = self.base / "external-leaf"
        external.mkdir()
        link = destination_parent / "file.bin"
        make_dir_link(link, external)
        self.links.append(link)
        with self.assertRaisesRegex(DurableMutationError, "REPARSE_POINT"):
            self._plan()

    def test_journal_leaf_reparse_is_rejected(self):
        external = self.base / "external-journal"
        external.mkdir()
        link = self.control / "transactions" / "TX-001.json"
        make_dir_link(link, external)
        self.links.append(link)
        with self.assertRaisesRegex(DurableMutationError, "JOURNAL_REPARSE_POINT"):
            self._plan()

    def test_journal_parent_reparse_is_rejected(self):
        shutil.rmtree(self.control / "transactions")
        external = self.base / "external-journal-parent"
        external.mkdir()
        link = self.control / "transactions"
        make_dir_link(link, external)
        self.links.append(link)
        with self.assertRaisesRegex(DurableMutationError, "REPARSE_POINT"):
            self._plan()
        self.assertEqual(list(external.iterdir()), [])

    def test_repeated_retry_is_idempotent(self):
        request = {"request": "stable"}
        context = {"context": "stable", "document_id": "DOC-STABLE"}
        first = self._plan(request=request, context=context)
        second = self._plan(request=request, context=context)
        self.assertEqual(first["manifest_sha256"], second["manifest_sha256"])
        self.store.materialize("TX-001", request=request, resolved_context=context)
        self.store.materialize("TX-001", request=request, resolved_context=context)
        self.store.commit("TX-001", request=request, resolved_context=context)
        replay = self.store.verify_committed("TX-001", request=request, resolved_context=context)
        self.assertEqual(replay["state"], "COMMITTED")
        files = [p for p in (self.managed / "docs").iterdir() if p.is_file()]
        self.assertEqual([p.name for p in files], ["file.bin"])


class DurableIngestRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.case_root = self.base / "cases"
        self.archive = CaseArchive(ROOT, self.case_root)

    def tearDown(self):
        self.tmp.cleanup()

    def _existing_case_decision(self, name="crash.txt"):
        made = self.archive.create("DURABLE SYNTHETIC CASE")
        raw = self.archive.inbox_root / name
        raw.write_bytes(b"durable ingest bytes")
        snap = self.archive.capture_inbox_file(name)
        self.archive.observe_snapshot(snap["snapshot_id"])
        decision = {
            "protocol": PROTOCOL,
            "source_relative_path": name,
            "snapshot_id": snap["snapshot_id"],
            "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "EXISTING_CASE",
            "reason": "Synthetic exact assignment for crash recovery.",
            "case_id": made["case_id"],
            "topology": synthetic_topology("DURABLE SYNTHETIC MATTER"),
            "document_category": "EVIDENCE_DOCUMENT",
            "document_title": "Durable synthetic evidence",
            "statements": [],
        }
        return made, raw, decision

    def test_after_copy_before_case_save_recovers_one_doc_and_one_record(self):
        made, raw, decision = self._existing_case_decision()
        original_save = self.archive._save_case
        injected = {"done": False}

        def fail_after_materialize(case):
            if case.get("documents") and not injected["done"]:
                injected["done"] = True
                raise RuntimeError("INJECTED_AFTER_DOC_BEFORE_CASE_SAVE")
            return original_save(case)

        self.archive._save_case = fail_after_materialize
        with self.assertRaisesRegex(RuntimeError, "INJECTED_AFTER_DOC_BEFORE_CASE_SAVE"):
            self.archive.commit_ingest(decision)
        persisted = self.archive.get(made["case_id"])["case"]
        self.assertEqual(persisted["documents"], [])
        physical_before = list((self.case_root / made["case_id"]).rglob("DOC-*"))
        self.assertEqual(len([p for p in physical_before if p.is_file()]), 1)
        self.assertTrue(raw.is_file())

        self.archive = CaseArchive(ROOT, self.case_root)
        recovered = self.archive.get(made["case_id"])["case"]
        self.assertEqual(len(recovered["documents"]), 1)
        physical_after = list((self.case_root / made["case_id"]).rglob("DOC-*"))
        self.assertEqual(len([p for p in physical_after if p.is_file()]), 1)
        result = self.archive.commit_ingest(decision)
        final_case = self.archive.get(made["case_id"])["case"]
        self.assertEqual(len(final_case["documents"]), 1)
        self.assertEqual(final_case["documents"][0]["document_id"], result["document_id"])
        self.assertFalse(raw.exists())

    def test_committed_ingest_replay_rejects_document_tamper(self):
        made, _, decision = self._existing_case_decision("tamper.txt")
        first = self.archive.commit_ingest(decision)
        case = self.archive.get(made["case_id"])["case"]
        self.assertEqual(len(case["documents"]), 1)
        document_path = pathlib.Path(case["documents"][0]["local_path"])
        document_path.write_bytes(b"tampered after commit")
        with self.assertRaisesRegex(DurableMutationError, "COMMITTED_EFFECT_TAMPERED"):
            self.archive.commit_ingest(decision)
        receipt_store = json.loads(self.archive.ingest_receipts_path.read_text(encoding="utf-8"))
        receipt = next(row for row in receipt_store["receipts"] if row["ingest_id"] == first["ingest_id"])
        self.assertEqual(receipt["state"], "COMMITTED")


# Bind committed ingest receipts to the exact durable transaction identity.
def _receipt_pointer_swap_rejected(self):
    _, _, first_decision = self._existing_case_decision("pointer-one.txt")
    first = self.archive.commit_ingest(first_decision)
    _, _, second_decision = self._existing_case_decision("pointer-two.txt")
    second = self.archive.commit_ingest(second_decision)
    store = json.loads(self.archive.ingest_receipts_path.read_text(encoding="utf-8"))
    for row in store["receipts"]:
        if row["ingest_id"] == first["ingest_id"]:
            row["durable_transaction_id"] = second["durable_transaction_id"]
    self.archive.ingest_receipts_path.write_text(json.dumps(store), encoding="utf-8")
    with self.assertRaisesRegex(RuntimeError, "DURABLE_INGEST_TRANSACTION_BINDING_MISMATCH"):
        self.archive.commit_ingest(first_decision)

DurableIngestRecoveryTests.test_committed_receipt_pointer_swap_is_rejected = _receipt_pointer_swap_rejected


# CS1 regression gates for the substantive Original review defects.
def _cs1_directory_flush_failure_stops_before_journal(self):
    destination = self.managed / "docs" / "file.bin"
    with mock.patch.object(self.store, "_flush_directory_strict", side_effect=DurableMutationError("INJECTED_DIRECTORY_FLUSH_FAIL")):
        with self.assertRaisesRegex(DurableMutationError, "INJECTED_DIRECTORY_FLUSH_FAIL"):
            self._plan(tx="TX-FLUSH")
    self.assertFalse(destination.exists())
    with mock.patch.object(self.store, "_flush_directory_strict", side_effect=DurableMutationError("INJECTED_DIRECTORY_FLUSH_FAIL")):
        with self.assertRaisesRegex(DurableMutationError, "INJECTED_DIRECTORY_FLUSH_FAIL"):
            self.store.materialize("TX-FLUSH")
    self.assertFalse(destination.exists())


def _cs1_concurrent_same_tx_changed_identity_fails_closed(self):
    barrier = threading.Barrier(2)
    results = []
    def worker(context):
        store = self._store()
        barrier.wait()
        try:
            store.plan_file("TX-RACE", {"request":"stable"}, context,
                source_path=self.source, expected_sha256=self.digest, expected_size=self.size,
                destination_relative_path="race/file.bin", managed_root="managed")
            results.append("OK")
        except DurableMutationError as exc:
            results.append(str(exc))
    a=threading.Thread(target=worker,args=({"context":"A"},))
    b=threading.Thread(target=worker,args=({"context":"B"},))
    a.start(); b.start(); a.join(); b.join()
    self.assertEqual(results.count("OK"), 1)
    self.assertEqual(len(results), 2)
    self.assertTrue(any("CONTEXT_MISMATCH" in row for row in results if row != "OK"))
    self.store.get_transaction("TX-RACE")


def _cs1_root_remap_is_rejected(self):
    self._plan(tx="TX-ROOT")
    alternate = self.base / "managed-alt"; alternate.mkdir()
    remapped = DurableMutationStore(self.control, managed_roots={"managed":alternate},
        source_roots={"source":self.sources}, recover_on_init=False)
    with self.assertRaisesRegex(DurableMutationError, "ROOT_BINDING_MISMATCH"):
        remapped.get_transaction("TX-ROOT")


def _cs1_reserved_control_and_source_destinations_rejected(self):
    broad = DurableMutationStore(self.base / "control-wide", managed_roots={"all":self.base},
        source_roots={"source":self.sources}, recover_on_init=False)
    for target in [self.base / "control-wide" / "evil.bin", self.sources / "evil.bin"]:
        with self.subTest(target=target):
            with self.assertRaisesRegex(DurableMutationError, "DESTINATION_(CONTROL|SOURCE)_PATH"):
                broad.plan_file("TX-RSV-"+str(len(str(target))), {"r":1}, {"c":1},
                    source_path=self.source, expected_sha256=self.digest, expected_size=self.size,
                    destination_path=target)


def _cs1_drive_relative_escape_rejected(self):
    with self.assertRaises((ValueError, DurableMutationError)):
        self._plan(tx="TX-DRIVE", dest="C:escape.bin")


def _cs1_parent_swap_is_blocked_while_pinned(self):
    self._plan(tx="TX-PIN", dest="pin/file.bin")
    parent=self.managed / "pin"; displaced=self.managed / "pin-moved"
    real_link = __import__('os').link
    attempts=[]
    def hostile_link(src,dst,*args,**kwargs):
        try:
            __import__('os').rename(parent, displaced)
            attempts.append("SWAPPED")
        except OSError:
            attempts.append("BLOCKED")
        return real_link(src,dst,*args,**kwargs)
    with mock.patch("durable_mutation.os.link", side_effect=hostile_link):
        self.store.materialize("TX-PIN")
    self.assertEqual(attempts, ["BLOCKED"])
    self.assertTrue((parent / "file.bin").is_file())


def _cs1_receipt_downgrade_is_rejected(self):
    _, _, decision = self._existing_case_decision("downgrade.txt")
    first = self.archive.commit_ingest(decision)
    store = json.loads(self.archive.ingest_receipts_path.read_text(encoding="utf-8"))
    for row in store["receipts"]:
        if row["ingest_id"] == first["ingest_id"]:
            row.pop("durable_transaction_id", None)
            row.pop("durable_ingest_version", None)
    self.archive.ingest_receipts_path.write_text(json.dumps(store), encoding="utf-8")
    with self.assertRaisesRegex(RuntimeError, "DURABLE_INGEST_RECEIPT_DOWNGRADE_DETECTED"):
        self.archive.commit_ingest(decision)

DurableMutationTests.test_cs1_directory_flush_failure_stops_before_journal = _cs1_directory_flush_failure_stops_before_journal
DurableMutationTests.test_cs1_concurrent_same_tx_changed_identity_fails_closed = _cs1_concurrent_same_tx_changed_identity_fails_closed
DurableMutationTests.test_cs1_root_remap_is_rejected = _cs1_root_remap_is_rejected
DurableMutationTests.test_cs1_reserved_control_and_source_destinations_rejected = _cs1_reserved_control_and_source_destinations_rejected
DurableMutationTests.test_cs1_drive_relative_escape_rejected = _cs1_drive_relative_escape_rejected
DurableMutationTests.test_cs1_parent_swap_is_blocked_while_pinned = _cs1_parent_swap_is_blocked_while_pinned
DurableIngestRecoveryTests.test_cs1_receipt_downgrade_is_rejected = _cs1_receipt_downgrade_is_rejected


def _cs1_live_root_replacement_is_rejected(self):
    self._plan(tx="TX-LIVE-ROOT")
    old = self.base / "managed-old"
    self.managed.rename(old)
    self.managed.mkdir()
    with self.assertRaisesRegex(DurableMutationError, "CURRENT_ROOT_BINDING_MISMATCH"):
        self.store.get_transaction("TX-LIVE-ROOT")


def _cs1_same_identity_concurrent_plan_is_idempotent(self):
    barrier=threading.Barrier(2); results=[]
    def worker():
        store=self._store(); barrier.wait()
        try:
            row=store.plan_file("TX-SAME", {"r":1}, {"c":1}, source_path=self.source,
                expected_sha256=self.digest, expected_size=self.size,
                destination_relative_path="same/file.bin", managed_root="managed")
            results.append(row["manifest_sha256"])
        except Exception as exc:
            results.append("ERR:"+repr(exc))
    a=threading.Thread(target=worker); b=threading.Thread(target=worker)
    a.start(); b.start(); a.join(); b.join()
    self.assertEqual(len(results),2)
    self.assertFalse(any(x.startswith("ERR:") for x in results))
    self.assertEqual(len(set(results)),1)


def _cs1_journal_parent_swap_blocked_during_state_replace(self):
    self._plan(tx="TX-JPIN")
    real_replace=__import__('os').replace
    journal_parent=self.control / "transactions"; moved=self.control / "transactions-moved"
    attempts=[]
    def hostile_replace(src,dst,*args,**kwargs):
        try:
            __import__('os').rename(journal_parent,moved)
            attempts.append("SWAPPED")
        except OSError:
            attempts.append("BLOCKED")
        return real_replace(src,dst,*args,**kwargs)
    with mock.patch("durable_mutation.os.replace", side_effect=hostile_replace):
        self.store.materialize("TX-JPIN")
    self.assertEqual(attempts,["BLOCKED"])
    self.assertEqual(self.store.get_transaction("TX-JPIN")["state"],"MATERIALIZED")

DurableMutationTests.test_cs1_live_root_replacement_is_rejected = _cs1_live_root_replacement_is_rejected
DurableMutationTests.test_cs1_same_identity_concurrent_plan_is_idempotent = _cs1_same_identity_concurrent_plan_is_idempotent
DurableMutationTests.test_cs1_journal_parent_swap_blocked_during_state_replace = _cs1_journal_parent_swap_blocked_during_state_replace


if __name__ == "__main__":
    unittest.main()
