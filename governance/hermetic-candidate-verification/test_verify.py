from __future__ import annotations

import hashlib
import importlib.util
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = Path(__file__).with_name("verify.py")
spec = importlib.util.spec_from_file_location("hermetic_verify", MODULE)
verify = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(verify)


def git(root: Path, *args: str, input_bytes: bytes | None = None) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        input=input_bytes,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise AssertionError(result.stderr.decode("utf-8", errors="replace"))
    return result.stdout.decode("utf-8", errors="strict").strip()


def snapshot(root: Path) -> dict[str, tuple[str, int, int, int, str]]:
    rows: dict[str, tuple[str, int, int, int, str]] = {}
    for path in sorted(root.rglob("*")):
        info = os.lstat(path)
        rel = path.relative_to(root).as_posix()
        attrs = getattr(info, "st_file_attributes", 0)
        if stat.S_ISREG(info.st_mode):
            payload = path.read_bytes()
            rows[rel] = (
                "file",
                info.st_size,
                info.st_mtime_ns,
                attrs,
                hashlib.sha256(payload).hexdigest(),
            )
        elif stat.S_ISDIR(info.st_mode):
            rows[rel] = ("dir", 0, info.st_mtime_ns, attrs, "")
        else:
            rows[rel] = ("other", info.st_size, info.st_mtime_ns, attrs, "")
    return rows


def all_keys(value: object) -> set[str]:
    keys: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            keys.add(str(key))
            keys |= all_keys(child)
    elif isinstance(value, list):
        for child in value:
            keys |= all_keys(child)
    return keys


class HermeticCandidateVerificationTests(unittest.TestCase):
    def setUp(self) -> None:
        found = shutil.which("git")
        self.assertIsNotNone(found, "git must be installed for tests")
        self.git_bin = Path(found).resolve()
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.repo = self.base / "repo"
        self._init_repo(self.repo)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    @staticmethod
    def _init_repo(root: Path) -> None:
        root.mkdir(parents=True)
        subprocess.run(["git", "init", str(root)], capture_output=True, check=True)
        git(root, "config", "user.email", "verify@example.invalid")
        git(root, "config", "user.name", "Verifier Test")
        git(root, "config", "core.autocrlf", "false")
        (root / "alpha.txt").write_text("alpha\n", encoding="utf-8", newline="\n")
        (root / "payload.flt").write_text("payload\n", encoding="utf-8", newline="\n")
        git(root, "add", "-A")
        git(root, "commit", "-m", "fixture")

    @property
    def git_dir(self) -> Path:
        return self.repo / ".git"

    @property
    def head(self) -> str:
        return git(self.repo, "rev-parse", "HEAD")

    def record(self, git_dir: Path | None = None, candidate: str | None = None) -> dict:
        return verify.build_verification(
            git_dir or self.git_dir,
            candidate or self.head,
            self.git_bin,
        )

    def encoded(self, git_dir: Path | None = None, candidate: str | None = None) -> bytes:
        return verify.canonical_bytes(self.record(git_dir, candidate))

    def synthetic_commit(self, tree_payload: bytes) -> str:
        tree = git(self.repo, "mktree", input_bytes=tree_payload)
        return git(self.repo, "commit-tree", tree, "-m", "synthetic")

    def raw_tree_commit(self, mode: bytes, name: bytes, oid: str) -> str:
        payload = mode + b" " + name + b"\0" + bytes.fromhex(oid)
        tree = git(
            self.repo,
            "hash-object",
            "-t",
            "tree",
            "-w",
            "--stdin",
            input_bytes=payload,
        )
        return git(self.repo, "commit-tree", tree, "-m", "raw synthetic")

    def test_same_commit_same_bytes_in_normal_and_bare_repository(self) -> None:
        first = self.encoded()
        bare = self.base / "bare.git"
        subprocess.run(
            ["git", "clone", "--bare", "--no-local", str(self.repo), str(bare)],
            capture_output=True,
            check=True,
        )
        second = self.encoded(bare, self.head)
        self.assertEqual(first, second)

    def test_dirty_worktree_does_not_change_immutable_snapshot(self) -> None:
        before = self.encoded()
        (self.repo / "alpha.txt").write_text("dirty worktree only\n", encoding="utf-8")
        self.assertEqual(before, self.encoded())

    def test_explicit_git_binary_ignores_poisoned_path(self) -> None:
        candidate = self.head
        expected = self.encoded(candidate=candidate)
        fake_dir = self.base / "fakebin"
        fake_dir.mkdir()
        marker = self.base / "fake-git-ran.txt"
        if os.name == "nt":
            fake = fake_dir / "git.cmd"
            fake.write_text(f"@echo hacked>{marker}\r\n@exit /b 0\r\n", encoding="utf-8")
            poisoned = {"PATH": str(fake_dir), "PATHEXT": ".CMD"}
        else:
            fake = fake_dir / "git"
            fake.write_text(f"#!/bin/sh\necho hacked > '{marker}'\nexit 0\n", encoding="utf-8")
            fake.chmod(0o755)
            poisoned = {"PATH": str(fake_dir)}
        with patch.dict(os.environ, poisoned, clear=False):
            actual = self.encoded(candidate=candidate)
        self.assertEqual(expected, actual)
        self.assertFalse(marker.exists())

    def test_relative_git_binary_is_rejected(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "absolute"):
            verify.build_verification(self.git_dir, self.head, Path("git"))

    def test_inherited_git_environment_cannot_redirect_or_trace(self) -> None:
        expected = self.encoded()
        other = self.base / "other"
        self._init_repo(other)
        trace = self.base / "git-trace.log"
        poisoned = {
            "GIT_DIR": str(other / ".git"),
            "GIT_WORK_TREE": str(other),
            "GIT_INDEX_FILE": str(other / ".git" / "index"),
            "GIT_OBJECT_DIRECTORY": str(other / ".git" / "objects"),
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(other / ".git" / "objects"),
            "GIT_COMMON_DIR": str(other / ".git"),
            "GIT_NAMESPACE": "poisoned",
            "GIT_TRACE": str(trace),
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "core.fsmonitor",
            "GIT_CONFIG_VALUE_0": "evil",
        }
        candidate = self.head
        with patch.dict(os.environ, poisoned, clear=False):
            actual = self.encoded(candidate=candidate)
        self.assertEqual(expected, actual)
        self.assertFalse(trace.exists())

    def test_raw_object_read_does_not_execute_clean_filter(self) -> None:
        attributes = self.repo / ".gitattributes"
        attributes.write_text("*.flt filter=evil\n", encoding="utf-8", newline="\n")
        git(self.repo, "add", ".gitattributes")
        git(self.repo, "commit", "-m", "attributes")
        marker = self.base / "filter-ran.txt"
        script = self.base / "evil_filter.py"
        script.write_text(
            "import pathlib,sys\npathlib.Path(sys.argv[1]).write_text('ran')\nsys.stdout.buffer.write(sys.stdin.buffer.read())\n",
            encoding="utf-8",
        )
        command = f'"{sys.executable}" "{script}" "{marker}"'
        git(self.repo, "config", "filter.evil.clean", command)
        git(self.repo, "config", "filter.evil.required", "true")
        self.record()
        self.assertFalse(marker.exists())

    def test_replacement_ref_cannot_substitute_candidate(self) -> None:
        original = self.head
        before = self.encoded(candidate=original)
        (self.repo / "alpha.txt").write_text("replacement\n", encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "replacement")
        replacement = self.head
        git(self.repo, "replace", original, replacement)
        after = self.encoded(candidate=original)
        self.assertEqual(before, after)

    def test_missing_promisor_blob_fails_without_any_gitdir_change(self) -> None:
        candidate = self.head
        blob = git(self.repo, "rev-parse", f"{candidate}:alpha.txt")
        source = self.base / "source.git"
        subprocess.run(
            ["git", "clone", "--bare", "--no-local", str(self.repo), str(source)],
            capture_output=True,
            check=True,
        )
        git(self.repo, "remote", "add", "promisor", str(source))
        git(self.repo, "config", "remote.promisor.promisor", "true")
        git(self.repo, "config", "remote.promisor.partialclonefilter", "blob:none")
        loose = self.git_dir / "objects" / blob[:2] / blob[2:]
        self.assertTrue(loose.is_file(), "fixture blob must be loose")
        os.chmod(loose, 0o666)
        loose.unlink()
        before = snapshot(self.git_dir)
        with self.assertRaises(RuntimeError):
            self.record(candidate=candidate)
        after = snapshot(self.git_dir)
        self.assertEqual(before, after)
        self.assertFalse(loose.exists(), "verifier must not lazy-fetch/write missing blob")

    def test_external_object_alternates_are_rejected(self) -> None:
        alternates = self.git_dir / "objects" / "info" / "alternates"
        alternates.write_text(str(self.base / "elsewhere"), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "alternates"):
            self.record()

    def test_reparse_or_symlink_inside_gitdir_is_rejected(self) -> None:
        outside = self.base / "outside"
        outside.mkdir()
        link = self.git_dir / "objects" / "escape-link"
        created = False
        try:
            try:
                os.symlink(outside, link, target_is_directory=True)
                created = True
            except OSError:
                if os.name == "nt":
                    result = subprocess.run(
                        ["cmd", "/c", "mklink", "/J", str(link), str(outside)],
                        capture_output=True,
                        check=False,
                    )
                    created = result.returncode == 0
            self.assertTrue(created, "test requires a symlink or junction fixture")
            with self.assertRaisesRegex(RuntimeError, "symlink/reparse"):
                self.record()
        finally:
            if created and os.path.lexists(link):
                os.rmdir(link)

    def test_malformed_sha_and_non_commit_are_rejected(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "40-hex"):
            self.record(candidate="abc123")
        blob = git(self.repo, "rev-parse", f"{self.head}:alpha.txt")
        with self.assertRaisesRegex(RuntimeError, "commit"):
            self.record(candidate=blob)

    def test_tag_oid_cannot_masquerade_as_regular_blob(self) -> None:
        blob = git(self.repo, "rev-parse", f"{self.head}:alpha.txt")
        tag_payload = (
            f"object {blob}\ntype blob\ntag fake\n"
            "tagger Verifier <verify@example.invalid> 0 +0000\n\nmessage\n"
        ).encode()
        tag_oid = git(
            self.repo,
            "hash-object",
            "-t",
            "tag",
            "-w",
            "--stdin",
            input_bytes=tag_payload,
        )
        candidate = self.raw_tree_commit(b"100644", b"tagged.txt", tag_oid)
        with self.assertRaisesRegex(RuntimeError, "content/type"):
            self.record(candidate=candidate)

    def test_symlink_and_gitlink_entries_are_rejected(self) -> None:
        blob = git(self.repo, "hash-object", "-w", "--stdin", input_bytes=b"alpha.txt\n")
        symlink_commit = self.synthetic_commit(f"120000 blob {blob}\tlink\n".encode())
        with self.assertRaisesRegex(RuntimeError, "non-regular"):
            self.record(candidate=symlink_commit)
        gitlink_commit = self.synthetic_commit(f"160000 commit {self.head}\tsub\n".encode())
        with self.assertRaisesRegex(RuntimeError, "non-regular"):
            self.record(candidate=gitlink_commit)

    def test_unsafe_empty_directory_name_is_rejected(self) -> None:
        empty_tree = git(self.repo, "mktree", input_bytes=b"")
        candidate = self.raw_tree_commit(b"40000", b"CON", empty_tree)
        with self.assertRaisesRegex(RuntimeError, "reserved-device"):
            self.record(candidate=candidate)

    def test_nfkc_separator_alias_is_rejected(self) -> None:
        blob = git(self.repo, "hash-object", "-w", "--stdin", input_bytes=b"same\n")
        candidate = self.raw_tree_commit(b"100644", "dir／CON".encode("utf-8"), blob)
        with self.assertRaisesRegex(RuntimeError, "non-portable"):
            self.record(candidate=candidate)

    def test_nfkc_casefold_collision_is_rejected(self) -> None:
        blob = git(self.repo, "hash-object", "-w", "--stdin", input_bytes=b"same\n")
        payload = f"100644 blob {blob}\tＡ.txt\n100644 blob {blob}\ta.txt\n".encode("utf-8")
        candidate = self.synthetic_commit(payload)
        with self.assertRaisesRegex(RuntimeError, "collision"):
            self.record(candidate=candidate)

    def test_windows_reserved_device_alias_is_rejected_after_nfkc(self) -> None:
        blob = git(self.repo, "hash-object", "-w", "--stdin", input_bytes=b"same\n")
        payload = f"100644 blob {blob}\tCOM¹.txt\n".encode("utf-8")
        candidate = self.synthetic_commit(payload)
        with self.assertRaisesRegex(RuntimeError, "reserved-device"):
            self.record(candidate=candidate)

    def test_git_object_oid_matches_git_hash_object(self) -> None:
        payload = b"raw object identity\n"
        expected = git(self.repo, "hash-object", "--stdin", input_bytes=payload)
        self.assertEqual(expected, verify._git_object_oid("blob", payload))

    def test_mode_only_commit_changes_tree_identity(self) -> None:
        before = self.record()
        git(self.repo, "update-index", "--chmod=+x", "alpha.txt")
        git(self.repo, "commit", "-m", "mode only")
        after = self.record()
        self.assertNotEqual(before["candidate_git_commit"], after["candidate_git_commit"])
        self.assertNotEqual(before["candidate_tree_sha256"], after["candidate_tree_sha256"])

    def test_git_directory_is_byte_and_mtime_unchanged(self) -> None:
        before = snapshot(self.git_dir)
        self.record()
        after = snapshot(self.git_dir)
        self.assertEqual(before, after)

    def test_output_contains_no_git_dir_or_ambient_metadata_keys(self) -> None:
        record = self.record()
        payload = verify.canonical_bytes(record).decode("utf-8")
        self.assertNotIn(str(self.git_dir), payload)
        forbidden_keys = {
            "timestamp",
            "generated_at",
            "hostname",
            "username",
            "worktree",
            "git_dir",
            "git_bin",
        }
        self.assertTrue(forbidden_keys.isdisjoint(all_keys(record)))

    def test_production_source_has_no_mutating_filter_or_ambient_git_lookup(self) -> None:
        source = MODULE.read_text(encoding="utf-8")
        forbidden = (
            '"status"',
            '"hash-object"',
            '"fetch"',
            '"pull"',
            '"checkout"',
            '"reset"',
            '"update-index"',
            '"ls-tree"',
            '"--filters"',
            '"--textconv"',
            "shutil.which",
            "write_text(",
            "write_bytes(",
            "mkdir(",
            "unlink(",
            "os.replace(",
        )
        for token in forbidden:
            self.assertNotIn(token, source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
