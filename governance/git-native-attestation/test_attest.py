from __future__ import annotations

import importlib.util
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

MODULE = Path(__file__).with_name("attest.py")
spec = importlib.util.spec_from_file_location("git_attest", MODULE)
attest = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(attest)


def git(root: Path, *args: str, input_bytes: bytes | None = None) -> str:
    result = subprocess.run(["git", "-C", str(root), *args], input=input_bytes, capture_output=True, check=False)
    if result.returncode:
        raise AssertionError(result.stderr.decode("utf-8", errors="replace"))
    return result.stdout.decode("utf-8", errors="strict").strip()


class GitNativeAttestationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.a = self.base / "a"
        self.b = self.base / "different" / "b"
        self._init_repo(self.a)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    @staticmethod
    def _init_repo(root: Path) -> None:
        root.mkdir(parents=True)
        subprocess.run(["git", "init", str(root)], capture_output=True, check=True)
        git(root, "config", "user.email", "attest@example.invalid")
        git(root, "config", "user.name", "Attestation Test")
        git(root, "config", "core.autocrlf", "false")
        (root / "alpha.txt").write_text("alpha\n", encoding="utf-8", newline="\n")
        (root / "dir").mkdir()
        (root / "dir" / "beta.json").write_text('{"b":2}\n', encoding="utf-8", newline="\n")
        git(root, "add", "-A")
        git(root, "commit", "-m", "fixture")

    @staticmethod
    def _head(root: Path) -> str:
        return git(root, "rev-parse", "HEAD")

    def _bytes(self, root: Path) -> bytes:
        return attest.canonical_bytes(attest.build_attestation(root, self._head(root)))

    def _clone(self) -> None:
        self.b.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--no-hardlinks", str(self.a), str(self.b)], capture_output=True, check=True)

    def test_same_commit_same_bytes_across_time_and_worktree_path(self) -> None:
        first = self._bytes(self.a)
        time.sleep(1.05)
        self._clone()
        second = self._bytes(self.b)
        self.assertEqual(first, second)

    def test_dirty_worktree_fails_closed(self) -> None:
        (self.a / "alpha.txt").write_text("dirty\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "clean"):
            attest.build_attestation(self.a, self._head(self.a))

    def test_assume_unchanged_cannot_hide_dirty_worktree(self) -> None:
        git(self.a, "update-index", "--assume-unchanged", "alpha.txt")
        (self.a / "alpha.txt").write_text("hidden-dirty\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "clean"):
            attest.build_attestation(self.a, self._head(self.a))

    def test_staged_index_change_fails_closed_even_if_worktree_matches_head(self) -> None:
        oid = git(self.a, "hash-object", "-w", "--stdin", input_bytes=b"staged-only\n")
        git(self.a, "update-index", "--cacheinfo", f"100644,{oid},alpha.txt")
        with self.assertRaisesRegex(RuntimeError, "index must exactly match HEAD"):
            attest.build_attestation(self.a, self._head(self.a))

    def test_untracked_nonignored_file_fails_closed(self) -> None:
        (self.a / "untracked.txt").write_text("untracked\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "clean"):
            attest.build_attestation(self.a, self._head(self.a))

    def test_attestation_does_not_modify_git_index(self) -> None:
        raw_index = Path(git(self.a, "rev-parse", "--git-path", "index"))
        index = raw_index if raw_index.is_absolute() else self.a / raw_index
        before = (index.read_bytes(), index.stat().st_mtime_ns)
        attest.build_attestation(self.a, self._head(self.a))
        after = (index.read_bytes(), index.stat().st_mtime_ns)
        self.assertEqual(before, after)

    def test_candidate_head_mismatch_fails_closed(self) -> None:
        original = self._head(self.a)
        (self.a / "alpha.txt").write_text("second\n", encoding="utf-8", newline="\n")
        git(self.a, "add", "-A")
        git(self.a, "commit", "-m", "second")
        other = self._head(self.a)
        git(self.a, "reset", "--hard", original)
        with self.assertRaisesRegex(RuntimeError, "HEAD mismatch"):
            attest.build_attestation(self.a, other)

    def test_replacement_ref_cannot_substitute_candidate(self) -> None:
        original = self._head(self.a)
        before = attest.canonical_bytes(attest.build_attestation(self.a, original))
        (self.a / "alpha.txt").write_text("replacement\n", encoding="utf-8", newline="\n")
        git(self.a, "add", "-A")
        git(self.a, "commit", "-m", "replacement")
        replacement = self._head(self.a)
        git(self.a, "reset", "--hard", original)
        git(self.a, "replace", original, replacement)
        after = attest.canonical_bytes(attest.build_attestation(self.a, original))
        self.assertEqual(before, after)

    def test_mode_only_change_alters_identity(self) -> None:
        before = attest.build_attestation(self.a, self._head(self.a))
        git(self.a, "update-index", "--chmod=+x", "alpha.txt")
        git(self.a, "commit", "-m", "mode")
        git(self.a, "reset", "--hard", "HEAD")
        after = attest.build_attestation(self.a, self._head(self.a))
        self.assertNotEqual(before["candidate_git_commit"], after["candidate_git_commit"])
        self.assertNotEqual(before["candidate_tree_sha256"], after["candidate_tree_sha256"])

    def test_portable_nfkc_casefold_collision_rejected(self) -> None:
        oid = git(self.a, "hash-object", "-w", "--stdin", input_bytes=b"same\n")
        tree = git(
            self.a,
            "mktree",
            input_bytes=(f"100644 blob {oid}\tＡ.txt\n100644 blob {oid}\ta.txt\n").encode("utf-8"),
        )
        with self.assertRaisesRegex(RuntimeError, "portable path collision"):
            attest.collect_entries(self.a, tree)

    def test_git_symlink_rejected(self) -> None:
        oid = git(self.a, "hash-object", "-w", "--stdin", input_bytes=b"alpha.txt\n")
        git(self.a, "update-index", "--add", "--cacheinfo", f"120000,{oid},linked.txt")
        git(self.a, "commit", "-m", "symlink")
        git(self.a, "reset", "--hard", "HEAD")
        with self.assertRaisesRegex(RuntimeError, "non-regular"):
            attest.build_attestation(self.a, self._head(self.a))

    def test_gitlink_rejected(self) -> None:
        commit = self._head(self.a)
        oid = git(self.a, "hash-object", "-w", "--stdin", input_bytes=b"payload\n")
        tree = git(self.a, "mktree", input_bytes=(f"100644 blob {oid}\tregular.txt\n160000 commit {commit}\tsubmodule\n").encode())
        with self.assertRaisesRegex(RuntimeError, "non-regular"):
            attest.collect_entries(self.a, tree)

    def test_subdirectory_is_not_candidate_root(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "worktree root"):
            attest.build_attestation(self.a / "dir", self._head(self.a))

    def test_attestation_contains_no_worktree_or_clock_fields(self) -> None:
        payload = self._bytes(self.a).decode("utf-8")
        self.assertNotIn(str(self.a), payload)
        self.assertNotIn("generated_at", payload)
        self.assertNotIn("timestamp", payload)
        self.assertNotIn("worktree", payload)

    def test_production_module_has_no_artifact_write_primitives(self) -> None:
        source = MODULE.read_text(encoding="utf-8")
        for token in ("write_text(", "write_bytes(", "mkdir(", "unlink(", "os.replace(", "open(\""):
            self.assertNotIn(token, source)
        self.assertNotIn('"status"', source)

    def test_malformed_candidate_sha_rejected(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "40-hex"):
            attest.build_attestation(self.a, "abc123")


if __name__ == "__main__":
    unittest.main()
