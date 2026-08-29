import hashlib
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from case_archive import CaseArchive


class LegacyArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.case_root = pathlib.Path(self.tmp.name) / "cases"
        self.case_root.mkdir()
        (self.case_root / "INBOX").mkdir()
        self.civ = "CASE-CIV-000000000000000001"
        self.crim = "CASE-CRIM-000000000000000002"
        self._write_legacy_case(self.civ, self.crim, "ALPHA PERSON", "AUTHORITY ALPHA")
        self._write_legacy_case(self.crim, self.civ, "BETA PERSON", "AUTHORITY BETA")
        self.archive = CaseArchive(ROOT, self.case_root)

    def tearDown(self):
        self.tmp.cleanup()
    def _write_legacy_case(self, case_id, linked_id, person, authority):
        case_dir = self.case_root / case_id
        doc_dir = case_dir / "documents" / "LOCAL_IMMUTABLE_COPY"
        doc_dir.mkdir(parents=True)
        source_dir = self.case_root / "INBOX" / case_id
        source_dir.mkdir(parents=True)
        source = source_dir / "fixture.txt"
        payload = f"legacy evidence for {case_id}".encode("utf-8")
        source.write_bytes(payload)
        archive_copy = doc_dir / "fixture.txt"
        shutil.copyfile(source, archive_copy)
        digest = hashlib.sha256(payload).hexdigest().upper()
        docs = [{
            "filename": "fixture.txt",
            "document_type": "synthetic document",
            "authority": authority,
            "relationship": "legacy compatibility fixture",
            "source_path": str(source),
            "archive_path": str(archive_copy),
            "sha256": digest,
            "size_bytes": len(payload),
            "storage_class": "LOCAL_IMMUTABLE_COPY",
        }]
        record = {
            "case_id": case_id,
            "case_number": case_id.rsplit("-", 1)[-1],
            "subject": f"synthetic legacy case {person}",
            "stage": "synthetic stage",
            "primary_persons": [person],
            "cross_case_ids": [linked_id],
            "open_questions": ["synthetic question"],
            "source_status": "Local originals preserved in INBOX; archive copies hashed",
            "documents": docs,
            "updated_at": "2000-01-01T00:00:00",
        }
        (case_dir / "CASE.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        (case_dir / "CASE.md").write_text(f"# synthetic legacy case {person}\n", encoding="utf-8")
        (case_dir / "DOCUMENT-MANIFEST.json").write_text(json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8")

    def test_constructor_rebuilds_index_for_legacy_cases(self):
        index = json.loads((self.case_root / "INDEX.json").read_text(encoding="utf-8"))
        self.assertEqual(len(index["cases"]), 2)
        self.assertTrue(all(row["read_only"] for row in index["cases"]))
        self.assertTrue(all(row["schema_kind"] == "legacy-v0" for row in index["cases"]))

    def test_search_legacy_by_person_case_number_and_authority(self):
        self.assertEqual(self.archive.search("alpha person")[0]["case_id"], self.civ)
        self.assertEqual(self.archive.search("000000000000000001")[0]["case_id"], self.civ)
        self.assertEqual(self.archive.search("AUTHORITY ALPHA")[0]["case_id"], self.civ)

    def test_get_inventory_and_verify_legacy(self):
        got = self.archive.get(self.crim)
        self.assertTrue(got["read_only"])
        self.assertEqual(got["schema_kind"], "legacy-v0")
        inv = self.archive.inventory()
        self.assertEqual({x["case_id"] for x in inv["case_archives"]}, {self.civ, self.crim})
        verified = self.archive.verify(self.crim)
        self.assertTrue(verified["ok"], verified)
        self.assertTrue(verified["read_only"])

    def test_legacy_write_paths_are_blocked(self):
        with self.assertRaisesRegex(RuntimeError, "LEGACY_CASE_READ_ONLY_REQUIRES_MIGRATION"):
            self.archive.append(self.civ, "note", {"text": "should not write"})
        with self.assertRaisesRegex(RuntimeError, "LEGACY_CASE_READ_ONLY_REQUIRES_MIGRATION"):
            self.archive.register_document(self.civ, "x", "chat:test")

    def test_legacy_source_tamper_is_detected(self):
        record = self.archive.get(self.civ)["case"]
        pathlib.Path(record["documents"][0]["source_path"]).write_text("tampered", encoding="utf-8")
        result = self.archive.verify(self.civ)
        self.assertFalse(result["ok"])
        self.assertTrue(any(x.startswith("LEGACY_SOURCE_HASH_MISMATCH:") for x in result["errors"]))

    def test_legacy_manifest_mismatch_is_detected(self):
        manifest = self.case_root / self.civ / "DOCUMENT-MANIFEST.json"
        manifest.write_text("[]", encoding="utf-8")
        result = self.archive.verify(self.civ)
        self.assertIn("LEGACY_DOCUMENT_MANIFEST_MISMATCH", result["errors"])


    def test_legacy_schema_version_still_read_only(self):
        case_path = self.case_root / self.civ / "CASE.json"
        case = json.loads(case_path.read_text(encoding="utf-8"))
        case["schema_version"] = 9
        case_path.write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding="utf-8")
        self.archive.rebuild_index()
        self.assertTrue(self.archive.get(self.civ)["read_only"])
        with self.assertRaisesRegex(RuntimeError, "LEGACY_CASE_READ_ONLY_REQUIRES_MIGRATION"):
            self.archive.append(self.civ, "note", {"text": "blocked"})

    def test_legacy_source_outside_inbox_rejected(self):
        case_path = self.case_root / self.civ / "CASE.json"
        case = json.loads(case_path.read_text(encoding="utf-8"))
        source = pathlib.Path(case["documents"][0]["source_path"])
        outside = pathlib.Path(self.tmp.name) / "outside-source.txt"
        shutil.copyfile(source, outside)
        case["documents"][0]["source_path"] = str(outside)
        case_path.write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding="utf-8")
        manifest = self.case_root / self.civ / "DOCUMENT-MANIFEST.json"
        manifest.write_text(json.dumps(case["documents"], ensure_ascii=False, indent=2), encoding="utf-8")
        result = self.archive.verify(self.civ)
        self.assertTrue(any(x.startswith("LEGACY_SOURCE_PATH_INVALID:") for x in result["errors"]))


if __name__ == "__main__":
    unittest.main()
