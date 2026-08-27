from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

MODULE_PATH = Path(__file__).with_name("freeze.py")
spec = importlib.util.spec_from_file_location("iran_legal_freeze", MODULE_PATH)
freeze_mod = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(freeze_mod)

STAGE = "IRAN-LEGAL-DETERMINISTIC-FREEZE-INFRASTRUCTURE-001"


def git_raw(root: Path, *args: str, input_bytes: bytes | None = None) -> bytes:
    result = subprocess.run(["git", "-C", str(root), *args], input=input_bytes, capture_output=True, check=False)
    if result.returncode != 0:
        raise AssertionError(result.stderr.decode("utf-8", errors="replace"))
    return result.stdout


def git(root: Path, *args: str, input_bytes: bytes | None = None) -> str:
    return git_raw(root, *args, input_bytes=input_bytes).decode("utf-8", errors="strict").strip()


class DeterministicFreezeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.a = self.root / "candidate-a"
        self.b = self.root / "different" / "candidate-b"
        self.out = self.root / "out"
        self._init_repo(self.a)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    @staticmethod
    def _init_repo(root: Path) -> None:
        root.mkdir(parents=True)
        subprocess.run(["git", "init", str(root)], capture_output=True, check=True)
        git(root, "config", "user.email", "freeze@example.invalid")
        git(root, "config", "user.name", "Freeze Test")
        git(root, "config", "core.autocrlf", "false")
        (root / ".gitattributes").write_text("*.txt text\n", encoding="utf-8", newline="\n")
        (root / "src").mkdir()
        (root / "src" / "alpha.txt").write_text("alpha\n", encoding="utf-8", newline="\n")
        (root / "beta.json").write_text('{"b":2,"a":1}\n', encoding="utf-8", newline="\n")
        git(root, "add", "-A")
        git(root, "commit", "-m", "fixture: initial")

    @staticmethod
    def _head(root: Path) -> str:
        return git(root, "rev-parse", "HEAD")

    @staticmethod
    def _commit(root: Path, message: str) -> str:
        git(root, "add", "-A")
        git(root, "commit", "-m", message)
        return git(root, "rev-parse", "HEAD")

    def _clone(self, source: Path, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--no-hardlinks", str(source), str(target)], capture_output=True, check=True)
        git(target, "config", "user.email", "freeze@example.invalid")
        git(target, "config", "user.name", "Freeze Test")

    def _freeze(self, candidate: Path, name: str, *, candidate_id: str | None = None, metadata: dict | None = None):
        output = self.out / name
        digest, count = freeze_mod.freeze(candidate, output, STAGE, candidate_id or self._head(candidate), {} if metadata is None else metadata)
        return output, digest, count

    def test_same_commit_same_output_across_time_paths_and_checkout_eol(self) -> None:
        first, digest1, count1 = self._freeze(self.a, "first.json")
        time.sleep(1.05)
        self._clone(self.a, self.b)
        git(self.b, "config", "core.autocrlf", "true")
        alpha = self.b / "src" / "alpha.txt"
        alpha.write_bytes(b"alpha\r\n")
        self.assertEqual(git(self.b, "status", "--porcelain=v1"), "")
        second, digest2, count2 = self._freeze(self.b, "second.json")
        self.assertNotEqual((self.a / "src" / "alpha.txt").read_bytes(), alpha.read_bytes())
        self.assertEqual(first.read_bytes(), second.read_bytes())
        self.assertEqual(digest1, digest2)
        self.assertEqual(count1, count2)

    def test_sidecar_hashes_exact_manifest_bytes(self) -> None:
        output, digest, _ = self._freeze(self.a, "sidecar.json")
        exact = hashlib.sha256(output.read_bytes()).hexdigest()
        self.assertEqual(digest, exact)
        self.assertEqual(Path(str(output) + ".sha256").read_text(encoding="ascii"), exact + "\n")

    def test_dirty_worktree_fails_closed(self) -> None:
        (self.a / "src" / "alpha.txt").write_text("dirty\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "worktree must be clean"):
            self._freeze(self.a, "dirty.json")

    def test_candidate_sha_mismatch_fails_closed(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "HEAD changed|does not match"):
            self._freeze(self.a, "wrong-sha.json", candidate_id="0" * 40)

    def test_commit_mutation_changes_tree_and_freeze(self) -> None:
        before_path, digest1, _ = self._freeze(self.a, "before.json")
        before = json.loads(before_path.read_text(encoding="utf-8"))
        (self.a / "src" / "alpha.txt").write_text("changed\n", encoding="utf-8", newline="\n")
        self._commit(self.a, "fixture: mutate")
        after_path, digest2, _ = self._freeze(self.a, "after.json")
        after = json.loads(after_path.read_text(encoding="utf-8"))
        self.assertNotEqual(digest1, digest2)
        self.assertNotEqual(before["candidate_tree_sha256"], after["candidate_tree_sha256"])
        self.assertNotEqual(before["freeze_surface_sha256"], after["freeze_surface_sha256"])

    def test_output_inside_candidate_fails_before_parent_creation(self) -> None:
        parent = self.a / "new-evidence"
        with self.assertRaisesRegex(RuntimeError, "outside candidate root"):
            freeze_mod.freeze(self.a, parent / "freeze.json", STAGE, self._head(self.a), {})
        self.assertFalse(parent.exists())

    def test_candidate_manifest_preserves_legacy_tree_but_changes_freeze_surface(self) -> None:
        before_path, _, _ = self._freeze(self.a, "manifest-before.json")
        before = json.loads(before_path.read_text(encoding="utf-8"))
        (self.a / "RECONCILIATION-MANIFEST.json").write_text('{"stable":true}\n', encoding="utf-8", newline="\n")
        self._commit(self.a, "fixture: add legacy manifest")
        after_path, _, _ = self._freeze(self.a, "manifest-after.json")
        after = json.loads(after_path.read_text(encoding="utf-8"))
        self.assertEqual(before["candidate_tree_sha256"], after["candidate_tree_sha256"])
        self.assertEqual(before["governed_file_count"], after["governed_file_count"])
        self.assertNotEqual(before["freeze_surface_sha256"], after["freeze_surface_sha256"])
        self.assertEqual(after["freeze_file_count"], before["freeze_file_count"] + 1)

    def test_tracked_transient_is_excluded_from_both_hash_surfaces(self) -> None:
        before_path, _, _ = self._freeze(self.a, "transient-before.json")
        before = json.loads(before_path.read_text(encoding="utf-8"))
        cache = self.a / "__pycache__"
        cache.mkdir()
        (cache / "noise.pyc").write_bytes(b"compiled-noise")
        self._commit(self.a, "fixture: tracked transient")
        after_path, _, _ = self._freeze(self.a, "transient-after.json")
        after = json.loads(after_path.read_text(encoding="utf-8"))
        self.assertEqual(before["candidate_tree_sha256"], after["candidate_tree_sha256"])
        self.assertEqual(before["freeze_surface_sha256"], after["freeze_surface_sha256"])
        self.assertEqual(before["freeze_file_count"], after["freeze_file_count"])

    def test_git_symlink_mode_is_rejected_without_os_symlink_privilege(self) -> None:
        oid = git(self.a, "hash-object", "-w", "--stdin", input_bytes=b"src/alpha.txt\n")
        git(self.a, "update-index", "--add", "--cacheinfo", f"120000,{oid},linked.txt")
        git(self.a, "commit", "-m", "fixture: git symlink")
        git(self.a, "reset", "--hard", "HEAD")
        self.assertEqual(git(self.a, "status", "--porcelain=v1"), "")
        with self.assertRaisesRegex(RuntimeError, "non-regular Git entry rejected"):
            self._freeze(self.a, "git-symlink.json")

    def test_gitlink_non_regular_entry_is_rejected(self) -> None:
        commit = self._head(self.a)
        oid = git(self.a, "hash-object", "-w", "--stdin", input_bytes=b"payload\n")
        tree = git(self.a, "mktree", input_bytes=(f"100644 blob {oid}\tregular.txt\n160000 commit {commit}\tsubmodule\n").encode("utf-8"))
        with self.assertRaisesRegex(RuntimeError, "non-regular Git entry rejected"):
            freeze_mod.governed_entries(self.a, tree)

    def test_portable_casefold_path_collision_is_rejected(self) -> None:
        oid = git(self.a, "hash-object", "-w", "--stdin", input_bytes=b"same\n")
        tree = git(self.a, "mktree", input_bytes=(f"100644 blob {oid}\tA.txt\n100644 blob {oid}\ta.txt\n").encode("utf-8"))
        with self.assertRaisesRegex(RuntimeError, "portable path collision rejected"):
            freeze_mod.governed_entries(self.a, tree)

    def test_tree_identity_length_framing_blocks_delimiter_collision(self) -> None:
        u, w, v = "1" * 64, "2" * 64, "3" * 64
        suffix_u = f":100644:{u}"
        suffix_w = f":100644:{w}"
        first = [
            {"path": "a", "mode": "100644", "sha256": u},
            {"path": "b" + suffix_w + "\n" + "c", "mode": "100644", "sha256": v},
        ]
        second = [
            {"path": "a" + suffix_u + "\n" + "b", "mode": "100644", "sha256": w},
            {"path": "c", "mode": "100644", "sha256": v},
        ]
        naive = lambda rows: "\n".join(f"{row['path']}:{row['mode']}:{row['sha256']}" for row in rows)
        self.assertEqual(naive(first), naive(second))
        self.assertNotEqual(freeze_mod.tree_hash(first), freeze_mod.tree_hash(second))

    def test_metadata_allows_only_stable_cryptographic_identifiers(self) -> None:
        good = {"baseline_git_commit": "0" * 40, "source_sha256": "a" * 64}
        output, _, _ = self._freeze(self.a, "stable-metadata.json", metadata=good)
        self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["metadata"], good)
        bad_metadata = [{"recorded": "27 Aug 2026 10:42:12 UTC"}, {"generated_at": "2026-08-27T00:00:00Z"}, {"note": "2026-08-27T00:00:00+02:00"}, {"score": float("nan")}, {"baseline_git_commit": "2026-08-27T00:00:00Z"}, {"source_sha256": "not-a-digest"}, {"source": str(self.a)}, {"generated_at_2026-08-27T00:00:00Z_git_commit": "0" * 40}, {str(self.a) + "_git_commit": "0" * 40}]
        for index, metadata in enumerate(bad_metadata):
            with self.subTest(metadata=metadata):
                with self.assertRaises(RuntimeError):
                    self._freeze(self.a, f"bad-metadata-{index}.json", metadata=metadata)

    def test_identifier_and_candidate_sha_contract(self) -> None:
        head = self._head(self.a)
        with self.assertRaisesRegex(RuntimeError, "invalid stage"):
            freeze_mod.freeze(self.a, self.out / "stage.json", r"C:\temp\stage", head, {})
        with self.assertRaisesRegex(RuntimeError, "40-hex"):
            freeze_mod.freeze(self.a, self.out / "short.json", STAGE, "abc123", {})
        with self.assertRaisesRegex(RuntimeError, "invalid stage"):
            freeze_mod.freeze(self.a, self.out / "clock-stage.json", "FREEZE 27 AUG 2026 10:42:12 UTC", head, {})
        with self.assertRaisesRegex(RuntimeError, "date-like stage"):
            freeze_mod.freeze(self.a, self.out / "year-stage.json", "FREEZE-2026-STAGE", head, {})
        with self.assertRaisesRegex(RuntimeError, "date-like stage"):
            freeze_mod.freeze(self.a, self.out / "compact-clock-stage.json", "FREEZE-20260827T104212Z", head, {})

    def test_manifest_contains_no_wall_clock_or_absolute_candidate_path(self) -> None:
        stable = {"baseline_git_commit": "0" * 40}
        output, _, _ = self._freeze(self.a, "privacy.json", metadata=stable)
        payload = output.read_text(encoding="utf-8")
        record = json.loads(payload)
        self.assertEqual(record["candidate_git_commit"], self._head(self.a))
        self.assertEqual(record["metadata"], stable)
        self.assertNotIn("generated_at", payload)
        self.assertNotIn(str(self.a), payload)
        self.assertNotIn(self.a.as_posix(), payload)

    def test_windows_output_alias_spellings_fail_closed(self) -> None:
        if os.name != "nt":
            self.skipTest("Windows path-alias test")
        bad_names = ["alias.json.", "alias.json ", "alias.json:stream", "CON.json"]
        for name in bad_names:
            with self.subTest(name=name):
                with self.assertRaisesRegex(RuntimeError, "Windows|reserved"):
                    freeze_mod.freeze(self.a, self.out / name, STAGE, self._head(self.a), {})

    def test_output_lock_rejects_concurrent_writer_and_is_not_removed(self) -> None:
        output = self.out / "locked.json"
        output.parent.mkdir(parents=True)
        lock = output.with_name(output.name + ".lock")
        lock.write_text("other-writer", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "locked by another writer"):
            freeze_mod.freeze(self.a, output, STAGE, self._head(self.a), {})
        self.assertTrue(lock.exists())
        self.assertFalse(output.exists())

    def test_existing_output_pair_is_never_overwritten(self) -> None:
        output = self.out / "existing.json"
        output.parent.mkdir(parents=True)
        sidecar = Path(str(output) + ".sha256")
        sidecar.write_text("existing\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "output pair already exists"):
            freeze_mod.freeze(self.a, output, STAGE, self._head(self.a), {})
        self.assertEqual(sidecar.read_text(encoding="utf-8"), "existing\n")
        self.assertFalse(output.exists())
        self.assertFalse(output.with_name(output.name + ".lock").exists())

    def test_sidecar_failure_rolls_back_manifest_and_releases_lock(self) -> None:
        output = self.out / "rollback.json"
        real_atomic_write = freeze_mod.atomic_write
        calls = {"count": 0}
        def flaky_atomic_write(path: Path, payload: bytes) -> None:
            calls["count"] += 1
            if calls["count"] == 2:
                raise OSError("simulated sidecar failure")
            real_atomic_write(path, payload)
        with mock.patch.object(freeze_mod, "atomic_write", side_effect=flaky_atomic_write):
            with self.assertRaisesRegex(OSError, "simulated sidecar failure"):
                freeze_mod.freeze(self.a, output, STAGE, self._head(self.a), {})
        self.assertFalse(output.exists())
        self.assertFalse(Path(str(output) + ".sha256").exists())
        self.assertFalse(output.with_name(output.name + ".lock").exists())

    def test_postwrite_candidate_change_rolls_back_both_artifacts(self) -> None:
        output = self.out / "postwrite-race.json"
        failure = RuntimeError("candidate worktree must be clean before and after freeze")
        with mock.patch.object(
            freeze_mod, "assert_clean_git_candidate", side_effect=[None, None, failure]
        ):
            with self.assertRaisesRegex(RuntimeError, "worktree must be clean"):
                freeze_mod.freeze(self.a, output, STAGE, self._head(self.a), {})
        self.assertFalse(output.exists())
        self.assertFalse(Path(str(output) + ".sha256").exists())
        self.assertFalse(output.with_name(output.name + ".lock").exists())

    def test_output_reparse_ancestor_is_rejected_when_windows_junction_available(self) -> None:
        if os.name != "nt":
            self.skipTest("Windows junction test")
        actual = self.root / "actual-output"
        actual.mkdir()
        junction = self.root / "junction-output"
        result = subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(actual)], capture_output=True, text=True)
        if result.returncode != 0:
            self.skipTest("junction creation unavailable: " + result.stderr.strip())
        with self.assertRaisesRegex(RuntimeError, "link/reparse point"):
            freeze_mod.freeze(self.a, junction / "freeze.json", STAGE, self._head(self.a), {})

    def test_git_replacement_refs_cannot_substitute_candidate_objects(self) -> None:
        original = self._head(self.a)
        before, digest_before, _ = self._freeze(self.a, "replace-before.json")
        (self.a / "src" / "alpha.txt").write_text("replacement\n", encoding="utf-8", newline="\n")
        replacement = self._commit(self.a, "fixture: replacement commit")
        git(self.a, "reset", "--hard", original)
        git(self.a, "replace", original, replacement)
        self.assertEqual(self._head(self.a), original)
        self.assertEqual(freeze_mod.git_text(self.a, "status", "--porcelain=v1"), "")
        after, digest_after, _ = self._freeze(self.a, "replace-after.json", candidate_id=original)
        self.assertEqual(before.read_bytes(), after.read_bytes())
        self.assertEqual(digest_before, digest_after)

    def test_mode_only_commit_changes_candidate_and_freeze_hashes(self) -> None:
        before_path, _, _ = self._freeze(self.a, "mode-before.json")
        before = json.loads(before_path.read_text(encoding="utf-8"))
        git(self.a, "update-index", "--chmod=+x", "src/alpha.txt")
        git(self.a, "commit", "-m", "fixture: executable bit")
        git(self.a, "reset", "--hard", "HEAD")
        after_path, _, _ = self._freeze(self.a, "mode-after.json")
        after = json.loads(after_path.read_text(encoding="utf-8"))
        self.assertEqual(before["legacy_candidate_tree_sha256"], after["legacy_candidate_tree_sha256"])
        self.assertNotEqual(before["candidate_tree_sha256"], after["candidate_tree_sha256"])
        self.assertNotEqual(before["freeze_surface_sha256"], after["freeze_surface_sha256"])

    def test_overlapping_manifest_sidecar_namespaces_share_a_lock(self) -> None:
        output = self.out / "namespace.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        other_target = Path(str(output) + ".sha256")
        other_sidecar = Path(str(other_target) + ".sha256")
        other_locks = freeze_mod.acquire_output_locks(other_target, other_sidecar)
        try:
            shared_lock = Path(str(other_target) + ".lock")
            self.assertTrue(shared_lock.exists())
            with self.assertRaisesRegex(RuntimeError, "namespace is locked"):
                freeze_mod.freeze(self.a, output, STAGE, self._head(self.a), {})
            self.assertTrue(shared_lock.exists())
            self.assertFalse(Path(str(output) + ".lock").exists())
        finally:
            freeze_mod.release_output_locks(other_locks)

    def test_candidate_root_must_be_git_worktree_root(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "Git worktree root"):
            freeze_mod.freeze(self.a / "src", self.out / "subroot.json", STAGE, self._head(self.a), {})


if __name__ == "__main__":
    unittest.main()