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


class ArchiveRelocationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.root_a = self.base / "vault-a" / "cases"
        self.root_b = self.base / "vault-b" / "cases"
        self.archive = CaseArchive(ROOT, self.root_a)

    def tearDown(self):
        self.tmp.cleanup()

    def test_snapshot_survives_case_vault_relocation_without_duplication(self):
        f = self.archive.inbox_root / "move.txt"
        f.write_text("relocation-safe evidence", encoding="utf-8")
        snap = self.archive.capture_inbox_file("move.txt")
        self.archive.observe_snapshot(snap["snapshot_id"])
        before = json.loads(self.archive.snapshot_index_path.read_text(encoding="utf-8"))
        self.assertEqual(len(before["snapshots"]), 1)

        self.root_b.parent.mkdir(parents=True)
        shutil.move(str(self.root_a), str(self.root_b))
        moved = CaseArchive(ROOT, self.root_b)
        inventory = moved.prepare_inbox()
        self.assertTrue(all(x["snapshot_current"] for x in inventory["inbox_files"]))

        after = json.loads(moved.snapshot_index_path.read_text(encoding="utf-8"))
        self.assertEqual(len(after["snapshots"]), 1)
        record = after["snapshots"][0]
        self.assertEqual(record["snapshot_id"], snap["snapshot_id"])
        self.assertIn("snapshot_relative_path", record)
        self.assertTrue(str(self.root_b.resolve()) in record["snapshot_path"])

        ret = moved.retrieve_snapshot_text(snap["snapshot_id"], "a" * 64)
        self.assertEqual(ret["observed_text"], "relocation-safe evidence")
        self.assertTrue(moved.verify_text_retrieval(ret["retrieval_id"], "a" * 64)["ok"])


if __name__ == "__main__":
    unittest.main()
