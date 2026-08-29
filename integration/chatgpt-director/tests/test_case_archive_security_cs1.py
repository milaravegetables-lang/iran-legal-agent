import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DIRECTOR_DIR = ROOT / "integration/chatgpt-director"
sys.path.insert(0, str(DIRECTOR_DIR))

from case_archive import CaseArchive


def make_dir_link(link: pathlib.Path, target: pathlib.Path) -> None:
    if os.name == "nt":
        q_link = str(link).replace("'", "''")
        q_target = str(target).replace("'", "''")
        command = f"New-Item -ItemType Junction -Path '{q_link}' -Target '{q_target}' | Out-Null"
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command], check=True)
    else:
        os.symlink(target, link, target_is_directory=True)


def remove_dir_link(link: pathlib.Path) -> None:
    if not link.exists():
        return
    if os.name == "nt":
        os.rmdir(link)
    else:
        link.unlink()


class ArchiveSecurityCS1Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.case_root = self.base / "cases"
        self.archive = CaseArchive(ROOT, self.case_root)
        self.links: list[pathlib.Path] = []

    def tearDown(self):
        for link in reversed(self.links):
            try:
                remove_dir_link(link)
            except OSError:
                pass
        self.tmp.cleanup()

    def test_case_directory_junction_is_rejected(self):
        external = self.base / "external-case"
        external.mkdir()
        (external / "CASE.json").write_text("{}", encoding="utf-8")
        link = self.case_root / "CASE-CIV-000000000000000003"
        make_dir_link(link, external)
        self.links.append(link)
        with self.assertRaisesRegex(RuntimeError, "CASE_DIRECTORY_REPARSE_POINT"):
            self.archive.rebuild_index()

    def test_snapshot_hash_is_authenticated_before_observation(self):
        source = self.archive.inbox_root / "auth.txt"
        source.write_text("trusted snapshot bytes", encoding="utf-8")
        snap = self.archive.capture_inbox_file("auth.txt")
        record = self.archive._snapshot_record(snap["snapshot_id"])
        snapshot_file = pathlib.Path(record["snapshot_path"])
        snapshot_file.write_text("tampered snapshot bytes", encoding="utf-8")
        self.assertIsNone(self.archive._snapshot_file(record))
        with self.assertRaisesRegex(RuntimeError, "SNAPSHOT_HASH_MISMATCH"):
            self.archive.observe_snapshot(snap["snapshot_id"])
        observations = json.loads(self.archive.observations_path.read_text(encoding="utf-8"))
        self.assertEqual(observations["observations"], [])

    def test_snapshot_junction_outside_store_is_rejected(self):
        source = self.archive.inbox_root / "junction.txt"
        source.write_text("junction-safe bytes", encoding="utf-8")
        snap = self.archive.capture_inbox_file("junction.txt")
        record = self.archive._snapshot_record(snap["snapshot_id"])
        canonical = pathlib.Path(record["snapshot_path"])
        external = self.base / "external-snapshots"
        external.mkdir()
        external_copy = external / canonical.name
        shutil.copyfile(canonical, external_copy)
        link = self.archive.snapshots_root / "linked"
        make_dir_link(link, external)
        self.links.append(link)
        store = json.loads(self.archive.snapshot_index_path.read_text(encoding="utf-8"))
        row = store["snapshots"][0]
        row["snapshot_relative_path"] = f"linked/{canonical.name}"
        row["snapshot_path"] = str(link / canonical.name)
        self.archive.snapshot_index_path.write_text(json.dumps(store, indent=2), encoding="utf-8")
        canonical.unlink()
        with self.assertRaisesRegex(ValueError, "SNAPSHOT_FILE_MISSING"):
            self.archive.observe_snapshot(snap["snapshot_id"])

    def _write_legacy_case(self, case_id: str, source_path: pathlib.Path, archive_path: pathlib.Path, payload: bytes):
        digest = hashlib.sha256(payload).hexdigest().upper()
        docs = [{
            "filename": "fixture.txt",
            "source_path": str(source_path),
            "archive_path": str(archive_path),
            "sha256": digest,
            "size_bytes": len(payload),
            "storage_class": "LOCAL_IMMUTABLE_COPY",
        }]
        case_dir = self.case_root / case_id
        case_dir.mkdir()
        (case_dir / "documents" / "LOCAL_IMMUTABLE_COPY").mkdir(parents=True)
        record = {"case_id": case_id, "subject": "synthetic legacy fixture", "documents": docs}
        (case_dir / "CASE.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        (case_dir / "CASE.md").write_text("# synthetic legacy fixture\n", encoding="utf-8")
        (case_dir / "DOCUMENT-MANIFEST.json").write_text(json.dumps(docs, indent=2), encoding="utf-8")
        return record

    def test_legacy_source_junction_escape_is_rejected(self):
        payload = b"synthetic legacy bytes"
        external = self.base / "external-inbox"
        external.mkdir()
        external_file = external / "fixture.txt"
        external_file.write_bytes(payload)
        link = self.archive.inbox_root / "linked"
        make_dir_link(link, external)
        self.links.append(link)
        case_id = "CASE-CRIM-000000000000000004"
        archive_copy = self.case_root / case_id / "documents" / "LOCAL_IMMUTABLE_COPY" / "fixture.txt"
        self._write_legacy_case(case_id, link / "fixture.txt", archive_copy, payload)
        archive_copy.write_bytes(payload)
        self.archive.rebuild_index()
        result = self.archive.verify(case_id)
        self.assertTrue(any(x.startswith("LEGACY_SOURCE_PATH_INVALID:") for x in result["errors"]))


    def test_inbox_junction_is_rejected_before_capture(self):
        external = self.base / "external-capture"
        external.mkdir()
        (external / "fixture.txt").write_text("external bytes", encoding="utf-8")
        link = self.archive.inbox_root / "linked-capture"
        make_dir_link(link, external)
        self.links.append(link)
        with self.assertRaisesRegex(ValueError, "INBOX_PATH_REPARSE_POINT"):
            self.archive.capture_inbox_file("linked-capture/fixture.txt")


if __name__ == "__main__":
    unittest.main()
