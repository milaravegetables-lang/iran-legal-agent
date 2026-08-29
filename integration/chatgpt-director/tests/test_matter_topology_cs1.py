import hashlib
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
from datetime import datetime as RealDateTime

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

import matter_store as matter_store_module
from case_archive import CaseArchive
from case_ingest import PROTOCOL as INGEST_PROTOCOL
from matter_topology import PROTOCOL as TOPOLOGY_PROTOCOL
from tests.test_case_archive_security_cs1 import make_dir_link, remove_dir_link


class MatterTopologyCS1Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name) / "cases"
        self.archive = CaseArchive(ROOT, self.root)
        self.links = []

    def tearDown(self):
        for link in reversed(self.links):
            try: remove_dir_link(link)
            except OSError: pass
        matter_store_module.datetime = RealDateTime
        self.tmp.cleanup()
    def _snapshot(self, name, text="synthetic cs1 legal bytes"):
        src = self.archive.inbox_root / name
        src.write_text(text, encoding="utf-8")
        snap = self.archive.capture_inbox_file(name)
        self.archive.observe_snapshot(snap["snapshot_id"])
        return snap

    def _entity(self, name):
        return {"mode": "NEW", "new_entity": {"entity_type": "PERSON", "canonical_name": name, "aliases": []}}

    def _topology(self, title="CS1 MATTER", matter_id=None, proceeding_type="CIVIL", refs=None):
        matter = {"mode": "EXISTING", "matter_id": matter_id} if matter_id else {
            "mode": "NEW", "new_matter": {"title": title, "aliases": []}}
        return {"protocol": TOPOLOGY_PROTOCOL, "matter": matter,
            "proceeding": {"mode": "NEW", "new_proceeding": {
                "proceeding_type": proceeding_type, "title": title + " proceeding", "status": "OPEN",
                "external_case_numbers": [], "relations": [], "trigger_document_refs": refs or [],
                "participants": [{"entity": self._entity(title + " PERSON"),
                    "role_code": "PLAINTIFF" if proceeding_type == "CIVIL" else "COMPLAINANT",
                    "role_label": "synthetic role"}]}}}

    def _decision(self, name="cs1.txt", topology=None):
        snap = self._snapshot(name)
        return {"protocol": INGEST_PROTOCOL, "source_relative_path": name,
            "snapshot_id": snap["snapshot_id"], "snapshot_sha256": snap["snapshot_sha256"],
            "disposition": "NEW_CASE", "reason": "synthetic cs1 assignment",
            "new_case": {"display_name": "CS1 CASE", "aliases": [], "parties": []},
            "topology": topology or self._topology(), "document_category": "EVIDENCE_DOCUMENT",
            "document_title": "CS1 evidence", "statements": []}
    def _write_legacy_case(self, case_id, person):
        case_dir = self.root / case_id
        doc_dir = case_dir / "documents" / "LOCAL_IMMUTABLE_COPY"
        doc_dir.mkdir(parents=True)
        source_dir = self.root / "INBOX" / case_id
        source_dir.mkdir(parents=True, exist_ok=True)
        source = source_dir / "fixture.txt"
        payload = ("legacy evidence " + case_id).encode("utf-8")
        source.write_bytes(payload)
        archive_copy = doc_dir / "fixture.txt"
        shutil.copyfile(source, archive_copy)
        digest = hashlib.sha256(payload).hexdigest().upper()
        docs = [{"filename": "fixture.txt", "document_type": "synthetic",
            "authority": "SYNTHETIC", "relationship": "legacy fixture",
            "source_path": str(source), "archive_path": str(archive_copy),
            "sha256": digest, "size_bytes": len(payload), "storage_class": "LOCAL_IMMUTABLE_COPY"}]
        record = {"case_id": case_id, "case_number": case_id.rsplit("-", 1)[-1],
            "subject": "legacy " + person, "stage": "synthetic", "primary_persons": [person],
            "cross_case_ids": [], "open_questions": [], "source_status": "synthetic",
            "documents": docs, "updated_at": "2000-01-01T00:00:00"}
        (case_dir / "CASE.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        (case_dir / "CASE.md").write_text("# legacy " + person + "\n", encoding="utf-8")
        (case_dir / "DOCUMENT-MANIFEST.json").write_text(json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8")
        return case_dir

    def _reset_archive(self):
        self.archive = CaseArchive(ROOT, self.root)
    def test_leaf_reparse_files_fail_closed(self):
        result = self.archive.commit_ingest(self._decision("leaf.txt"))
        got = self.archive.matter_get(result["matter_id"])
        matter = got["matter"]
        matter_dir = pathlib.Path(got["matter_dir"])
        proc = matter["proceedings"][result["proceeding_id"]]
        folder = proc["archive_number"] + " - " + proc["proceeding_type"] + " - " + proc["title"]
        proc_dir = matter_dir / "03-Proceedings" / folder
        checks = [
            (matter_dir / "MATTER.json", "MATTER_JSON_REPARSE_POINT", lambda: self.archive.matter_get(result["matter_id"])),
            (matter_dir / "MATTER.md", "MATTER_MD_REPARSE_POINT", lambda: self.archive.matter_get(result["matter_id"])),
            (proc_dir / "PROCEEDING.json", "PROCEEDING_JSON_REPARSE_POINT", lambda: self.archive.matter_verify(result["matter_id"])),
            (proc_dir / "PROCEEDING.md", "PROCEEDING_MD_REPARSE_POINT", lambda: self.archive.matter_verify(result["matter_id"])),
        ]
        for idx, (leaf, code, action) in enumerate(checks):
            with self.subTest(leaf=leaf.name):
                original = leaf.read_bytes()
                leaf.unlink()
                external = pathlib.Path(self.tmp.name) / ("external-leaf-" + str(idx))
                external.mkdir()
                make_dir_link(leaf, external)
                try:
                    with self.assertRaisesRegex(RuntimeError, code): action()
                finally:
                    remove_dir_link(leaf)
                    leaf.write_bytes(original)
    def test_binding_fingerprint_mismatch_fails_closed(self):
        made = self.archive.create("FINGERPRINT CASE")
        case = self.archive.get(made["case_id"])["case"]
        first = self._topology("FINGERPRINT ONE")
        result = self.archive._matter_store.bind_case_unlocked(case, first, binding_id="TOP-FIXED-001")
        self.archive._save_case(case)
        self.archive._matter_store.finalize_binding_unlocked(result["binding_id"], case)
        changed = self._topology("FINGERPRINT CHANGED")
        case2 = self.archive.get(made["case_id"])["case"]
        with self.assertRaisesRegex(RuntimeError, "TOPOLOGY_BINDING_REPLAY_MISMATCH"):
            self.archive._matter_store.bind_case_unlocked(case2, changed, binding_id="TOP-FIXED-001")

    def test_pre_topology_committed_receipt_replays_but_new_old_form_rejected(self):
        old = {"protocol": INGEST_PROTOCOL, "source_relative_path": "old.txt",
            "snapshot_id": "SNAP-OLD", "snapshot_sha256": "a" * 64,
            "disposition": "NEW_CASE", "reason": "old accepted decision",
            "new_case": {"display_name": "OLD", "aliases": [], "parties": []},
            "document_category": "EVIDENCE_DOCUMENT", "document_title": "old", "statements": []}
        payload = json.dumps(old, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ingest_id = "ING-" + hashlib.sha256(payload).hexdigest()[:16].upper()
        decision_sha = hashlib.sha256(payload).hexdigest()
        legacy_root = pathlib.Path(self.tmp.name) / "pre-policy-cases"
        legacy_root.mkdir(parents=True)
        receipt = {"ingest_id": ingest_id, "decision_sha256": decision_sha,
            "protocol": INGEST_PROTOCOL, "state": "COMMITTED", "disposition": "NEW_CASE",
            "case_id": "CASE-20000101-AAAAAAAA", "committed_at": "2000-01-01T00:00:00Z"}
        (legacy_root / "INGEST-RECEIPTS.json").write_text(json.dumps({"schema_version":1,"receipts":[receipt]}), encoding="utf-8")
        archive = CaseArchive(ROOT, legacy_root)
        replay = archive.commit_ingest(old)
        self.assertTrue(replay["deduplicated"])
        new_old = dict(old); new_old["source_relative_path"] = "new-old.txt"
        with self.assertRaisesRegex(ValueError, "INGEST_TOPOLOGY_BINDING_REQUIRED"):
            archive.commit_ingest(new_old)
    def test_partial_matter_save_recovers_on_restart_and_retry(self):
        decision = self._decision("crash-save.txt", self._topology("CRASH RECOVERY"))
        real_atomic = matter_store_module.atomic_json
        seen = {"failed": False}
        def flaky(path, data):
            if pathlib.Path(path).name == "MATTER.json" and not seen["failed"]:
                seen["failed"] = True
                raise OSError("synthetic matter write crash")
            return real_atomic(path, data)
        matter_store_module.atomic_json = flaky
        try:
            with self.assertRaisesRegex(OSError, "synthetic matter write crash"):
                self.archive.commit_ingest(decision)
        finally:
            matter_store_module.atomic_json = real_atomic
        self.assertTrue(seen["failed"])
        recovered = CaseArchive(ROOT, self.root)
        txs = recovered._matter_store._transactions()["transactions"]
        self.assertEqual(len(txs), 1)
        tx = txs[0]
        self.assertEqual(tx["state"], "COMMITTED")
        self.assertTrue(recovered.matter_verify(tx["matter_id"])["ok"])
        case = recovered.get(tx["case_id"])["case"]
        self.assertEqual(case["matter_id"], tx["matter_id"])
        self.assertEqual(case["proceeding_id"], tx["proceeding_id"])
        self.assertEqual(len([d for d in case["documents"] if d.get("ingest_id")]), 1)
        self.assertEqual(len([e for e in case["events"] if e.get("ingest_id")]), 1)
        retry = recovered.commit_ingest(decision)
        self.assertEqual(retry["matter_id"], tx["matter_id"])
        self.assertEqual(retry["proceeding_id"], tx["proceeding_id"])
        matter = recovered.matter_get(tx["matter_id"])["matter"]
        self.assertEqual(len(matter["proceedings"]), 1)
        self.assertEqual(len(recovered._matter_store._entities()["entities"]), 1)
    def test_legacy_binding_ids_survive_midnight_restart(self):
        legacy_id = "CASE-CIV-000000000000000111"
        self._write_legacy_case(legacy_id, "MIDNIGHT PERSON")
        class DayOne(RealDateTime):
            @classmethod
            def now(cls, tz=None): return RealDateTime(2026, 8, 29, 23, 59, 50, tzinfo=tz)
        class DayTwo(RealDateTime):
            @classmethod
            def now(cls, tz=None): return RealDateTime(2026, 8, 30, 0, 0, 10, tzinfo=tz)
        matter_store_module.datetime = DayOne
        self._reset_archive()
        topology = self._topology("MIDNIGHT LEGACY")
        real_atomic = matter_store_module.atomic_json
        def flaky(path, data):
            if pathlib.Path(path).name == "MATTER.json":
                raise OSError("synthetic midnight crash")
            return real_atomic(path, data)
        matter_store_module.atomic_json = flaky
        try:
            with self.assertRaisesRegex(OSError, "synthetic midnight crash"):
                self.archive.topology_bind_case(legacy_id, topology)
        finally:
            matter_store_module.atomic_json = real_atomic
        tx = self.archive._matter_store._transactions()["transactions"][0]
        self.assertEqual(tx["identity_day"], "20260829")
        matter_store_module.datetime = DayTwo
        recovered = CaseArchive(ROOT, self.root)
        tx2 = recovered._matter_store._transactions()["transactions"][0]
        self.assertEqual(tx2["state"], "COMMITTED")
        self.assertTrue(tx2["matter_id"].startswith("MATTER-20260829-"))
        self.assertTrue(tx2["proceeding_id"].startswith("PR-20260829-"))
        again = recovered.topology_bind_case(legacy_id, topology)
        self.assertEqual(again["matter_id"], tx2["matter_id"])
        self.assertEqual(again["proceeding_id"], tx2["proceeding_id"])
    def test_legacy_external_link_preserves_case_bytes(self):
        legacy_id = "CASE-CRIM-000000000000000222"
        case_dir = self._write_legacy_case(legacy_id, "LEGACY PERSON")
        self._reset_archive()
        before_json = (case_dir / "CASE.json").read_bytes()
        before_md = (case_dir / "CASE.md").read_bytes()
        result = self.archive.topology_bind_case(legacy_id, self._topology("LEGACY LINK", proceeding_type="CRIMINAL"))
        self.assertEqual(before_json, (case_dir / "CASE.json").read_bytes())
        self.assertEqual(before_md, (case_dir / "CASE.md").read_bytes())
        link = self.archive._matter_store.external_link_for_case(legacy_id) if hasattr(self.archive._matter_store, "external_link_for_case") else self.archive._matter_store._legacy_link_for_case(legacy_id)
        self.assertEqual(link["matter_id"], result["matter_id"])
        self.assertEqual(link["proceeding_id"], result["proceeding_id"])
        self.assertTrue(self.archive.matter_verify(result["matter_id"])["ok"])
        self.assertTrue(self.archive.get(legacy_id)["read_only"])

    def test_legacy_cross_matter_document_reference_is_rejected(self):
        first_id = "CASE-CIV-000000000000000301"
        second_id = "CASE-CIV-000000000000000302"
        self._write_legacy_case(first_id, "FIRST LEGACY")
        self._write_legacy_case(second_id, "SECOND LEGACY")
        self._reset_archive()
        first = self.archive.topology_bind_case(first_id, self._topology("FIRST MATTER"))
        second = self.archive.topology_bind_case(second_id, self._topology("SECOND MATTER"))
        first_case = self.archive.get(first_id)["case"]
        legacy_doc_id = self.archive._matter_store.legacy_document_id(first_id, first_case["documents"][0])
        ref = {"case_id": first_id, "document_id": legacy_doc_id, "reason": "cross matter forbidden"}
        normal = self.archive.create("NORMAL CASE")
        bad = self._topology("BAD", matter_id=second["matter_id"], refs=[ref])
        before_tx = len(self.archive._matter_store._transactions()["transactions"])
        with self.assertRaisesRegex(ValueError, "TOPOLOGY_TRIGGER_DOCUMENT_CROSS_MATTER_FORBIDDEN"):
            self.archive.topology_bind_case(normal["case_id"], bad)
        self.assertEqual(before_tx, len(self.archive._matter_store._transactions()["transactions"]))
        normal_case = self.archive.get(normal["case_id"])["case"]
        self.assertIsNone(normal_case.get("matter_id"))
    def test_all_topology_control_files_reject_reparse(self):
        controls = [
            (self.archive._matter_store.entity_path, "ENTITY_REGISTRY_REPARSE_POINT", lambda: self.archive._matter_store._entities()),
            (self.archive._matter_store.index_path, "MATTER_INDEX_REPARSE_POINT", lambda: self.archive._matter_store._index()),
            (self.archive._matter_store.transactions_path, "MATTER_TRANSACTIONS_REPARSE_POINT", lambda: self.archive._matter_store._transactions()),
            (self.archive._matter_store.legacy_links_path, "LEGACY_TOPOLOGY_LINKS_REPARSE_POINT", lambda: self.archive._matter_store._legacy_links()),
        ]
        for idx, (leaf, code, action) in enumerate(controls):
            with self.subTest(control=leaf.name):
                original = leaf.read_bytes()
                leaf.unlink()
                external = pathlib.Path(self.tmp.name) / ("control-" + str(idx))
                external.mkdir()
                make_dir_link(leaf, external)
                try:
                    with self.assertRaisesRegex(RuntimeError, code): action()
                finally:
                    remove_dir_link(leaf)
                    leaf.write_bytes(original)


if __name__ == "__main__":
    unittest.main()

# Additional late-write recovery scenarios are attached dynamically to keep the fixture readable.
def _late_recovery(self):
    for target_name, target_kind in (("PROCEEDING.md", "text"), ("MATTER-INDEX.json", "json")):
        with self.subTest(target=target_name):
            name = "late-" + target_name.replace(".", "-").lower() + ".txt"
            decision = self._decision(name, self._topology("LATE " + target_name))
            real_json, real_text = matter_store_module.atomic_json, matter_store_module.atomic_text
            seen = {"failed": False}
            def flaky_json(path, data):
                if target_kind == "json" and pathlib.Path(path).name == target_name and not seen["failed"]:
                    seen["failed"] = True; raise OSError("synthetic late crash")
                return real_json(path, data)
            def flaky_text(path, data):
                if target_kind == "text" and pathlib.Path(path).name == target_name and not seen["failed"]:
                    seen["failed"] = True; raise OSError("synthetic late crash")
                return real_text(path, data)
            matter_store_module.atomic_json, matter_store_module.atomic_text = flaky_json, flaky_text
            try:
                with self.assertRaisesRegex(OSError, "synthetic late crash"):
                    self.archive.commit_ingest(decision)
            finally:
                matter_store_module.atomic_json, matter_store_module.atomic_text = real_json, real_text
            self.assertTrue(seen["failed"])
            self.archive = CaseArchive(ROOT, self.root)
            retry = self.archive.commit_ingest(decision)
            self.assertTrue(self.archive.matter_verify(retry["matter_id"])["ok"])
            self.assertEqual(len(self.archive.matter_get(retry["matter_id"])["matter"]["proceedings"]), 1)

MatterTopologyCS1Tests.test_late_render_and_index_failures_recover = _late_recovery
def _committed_replay_no_rollback(self):
    first_topology = self._topology("REPLAY ROOT")
    first_decision = self._decision("replay-one.txt", first_topology)
    first = self.archive.commit_ingest(first_decision)
    second_topology = self._topology("REPLAY CHILD", matter_id=first["matter_id"])
    second_decision = self._decision("replay-two.txt", second_topology)
    second = self.archive.commit_ingest(second_decision)
    before = self.archive.matter_get(first["matter_id"])["matter"]
    self.assertEqual(len(before["proceedings"]), 2)
    case = self.archive.get(first["case_id"])["case"]
    first_ingest_id = self.archive._ingest_id(first_decision)
    replay = self.archive._matter_store.bind_case_unlocked(case, first_topology, binding_id=first_ingest_id)
    self.assertEqual(replay["proceeding_id"], first["proceeding_id"])
    after = self.archive.matter_get(first["matter_id"])["matter"]
    self.assertEqual(len(after["proceedings"]), 2)
    self.assertIn(second["proceeding_id"], after["proceedings"])
    self.assertTrue(self.archive.matter_verify(first["matter_id"])["ok"])

MatterTopologyCS1Tests.test_committed_replay_does_not_roll_back_newer_proceedings = _committed_replay_no_rollback
