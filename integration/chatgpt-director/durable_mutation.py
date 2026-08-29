"""Small, local write-ahead substrate for durable file materialization.

The store deliberately manages only files that it has planned.  It does not
claim an atomic transaction across a caller's metadata store: callers plan and
materialize a file, persist their metadata, then mark the file transaction
committed.  A restart can safely finish an uncommitted file effect, but never
guesses or deletes caller-owned data.
"""

from __future__ import annotations

import copy
import ctypes
import hashlib
import json
import os
import re
import stat
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any, Mapping, Sequence


JOURNAL_SCHEMA_VERSION = 2
MANIFEST_SCHEMA_VERSION = 1
STATE_PLANNED = "PLANNED"
STATE_MATERIALIZED = "MATERIALIZED"
STATE_COMMITTED = "COMMITTED"
_STATES = {STATE_PLANNED, STATE_MATERIALIZED, STATE_COMMITTED}
_TRANSACTION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_ROOT_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
_EFFECT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class DurableMutationError(RuntimeError):
    """A durable-mutation invariant failed and the operation was stopped."""


def canonical_json_bytes(value: Any) -> bytes:
    """Return the one canonical JSON representation used for replay identity."""

    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("DURABLE_MUTATION_CANONICAL_JSON_REQUIRED") from exc


def canonical_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_reparse_point(path: Path) -> bool:
    """Detect both POSIX links and Windows reparse points without following them."""

    try:
        info = os.lstat(path)
    except OSError:
        return False
    attrs = getattr(info, "st_file_attributes", 0)
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return stat.S_ISLNK(info.st_mode) or bool(attrs & reparse)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def trust_anchored(fn):
    @wraps(fn)
    def wrapped(self, *args, **kwargs):
        with self._operation_trust_anchor():
            return fn(self, *args, **kwargs)
    return wrapped


class DurableMutationStore:
    """A filesystem-only write-ahead journal for deterministic file effects.

    ``managed_roots`` and ``source_roots`` are mappings of stable labels to
    absolute local roots.  A planned effect stores only those labels and paths
    relative to their roots, keeping replay independent of a caller's current
    working directory.  The source must be authenticated by SHA-256 and size
    at planning time and again before a copy is made.
    """

    def __init__(
        self,
        control_root: Path | str,
        managed_roots: Mapping[str, Path | str] | Sequence[Path | str],
        source_roots: Mapping[str, Path | str] | Sequence[Path | str] | None = None,
        *,
        recover_on_init: bool = True,
    ) -> None:
        self.control_root = self._absolute_path(control_root)
        self._ensure_directory(self.control_root, "CONTROL_ROOT")
        self._flush_directory_strict(self.control_root.parent)
        self.transactions_root = self.control_root / "transactions"
        self._ensure_directory(self.transactions_root, "JOURNAL_ROOT")
        self._flush_directory_strict(self.control_root)
        self.managed_roots = self._normalise_roots(managed_roots, "managed")
        self.source_roots = self._normalise_roots(source_roots or {}, "source")
        if not self.managed_roots:
            raise ValueError("DURABLE_MUTATION_MANAGED_ROOT_REQUIRED")
        self.root_bindings = self._root_bindings()
        self.root_bindings_sha256 = canonical_sha256(self.root_bindings)
        self._validate_reserved_root_relationships()
        if recover_on_init:
            self.recover()

    # ---- Public API -------------------------------------------------

    @trust_anchored
    def plan_file(
        self,
        transaction_id: str,
        request: Any,
        resolved_context: Any,
        *,
        source_path: Path | str | None = None,
        source_root: str | None = None,
        source_relative_path: Path | str | None = None,
        expected_sha256: str,
        expected_size: int | None = None,
        expected_size_bytes: int | None = None,
        destination_path: Path | str | None = None,
        managed_root: str | None = None,
        destination_relative_path: Path | str | None = None,
        effect_id: str = "FILE-0001",
    ) -> dict[str, Any]:
        """Persist a single immutable file plan before any destination IO.

        Paths may be supplied as absolute paths (which must fall inside a
        configured root), or as a root label plus a relative path.  Repeating
        the exact call is idempotent.  Reusing the transaction ID with any
        different request, resolved context, or manifest fails closed.
        """

        transaction_id = self._validate_transaction_id(transaction_id)
        effect_id = self._validate_effect_id(effect_id)
        size = self._normalise_size(expected_size, expected_size_bytes)
        expected_sha = self._normalise_sha(expected_sha256)
        source_root_id, source_rel = self._resolve_plan_path(
            roots=self.source_roots,
            root_id=source_root,
            relative_path=source_relative_path,
            absolute_path=source_path,
            kind="SOURCE",
        )
        destination_root_id, destination_rel = self._resolve_plan_path(
            roots=self.managed_roots,
            root_id=managed_root,
            relative_path=destination_relative_path,
            absolute_path=destination_path,
            kind="DESTINATION",
        )

        # Authentication is done before intent persistence as well as before
        # every copy.  This prevents a caller from journalling an unauthenticated
        # source and then treating a later source mutation as authoritative.
        self._authenticate_source(self._path_under_root(self.source_roots[source_root_id], source_rel, "SOURCE"), expected_sha, size)
        self._validate_destination_path(
            self._path_under_root(self.managed_roots[destination_root_id], destination_rel, "DESTINATION"),
            create_parent=False,
        )

        effect = {
            "effect_id": effect_id,
            "kind": "FILE_MATERIALIZATION_V1",
            "source": {
                "root_id": source_root_id,
                "relative_path": source_rel,
                "sha256": expected_sha,
                "size_bytes": size,
            },
            "destination": {
                "root_id": destination_root_id,
                "relative_path": destination_rel,
            },
            "sha256": expected_sha,
            "size_bytes": size,
        }
        manifest = {"schema_version": MANIFEST_SCHEMA_VERSION, "effects": [effect]}
        request_sha = canonical_sha256(request)
        context_sha = canonical_sha256(resolved_context)
        manifest_sha = canonical_sha256(manifest)

        journal_path = self._journal_path(transaction_id)
        if journal_path.exists() or is_reparse_point(journal_path):
            self._flush_directory_strict(journal_path.parent)
            record = self._read_record(transaction_id)
            self._assert_replay_identity(record, request, request_sha, resolved_context, context_sha, manifest, manifest_sha)
            return copy.deepcopy(record)

        record = {
            "schema_version": JOURNAL_SCHEMA_VERSION,
            "transaction_id": transaction_id,
            "request": copy.deepcopy(request),
            "request_sha256": request_sha,
            "resolved_context": copy.deepcopy(resolved_context),
            "resolved_context_sha256": context_sha,
            "root_bindings": copy.deepcopy(self.root_bindings),
            "root_bindings_sha256": self.root_bindings_sha256,
            "state": STATE_PLANNED,
            "manifest": manifest,
            "manifest_sha256": manifest_sha,
            "planned_at": _utc_now(),
        }
        # This is the sole operation that creates a journal.  It completes,
        # fsyncs and atomically publishes before materialize() can create a
        # managed destination file.
        self._write_record(record)
        return copy.deepcopy(record)

    @trust_anchored
    def materialize(
        self,
        transaction_id: str,
        request: Any | None = None,
        resolved_context: Any | None = None,
    ) -> dict[str, Any]:
        """Complete every planned file effect, accepting only exact retries."""

        self._flush_directory_strict(self.transactions_root)
        record = self._read_record(transaction_id)
        self._assert_optional_identity(record, request, resolved_context)
        if record["state"] == STATE_COMMITTED:
            return self.verify_committed(transaction_id, request=request, resolved_context=resolved_context)

        effects = []
        for effect in record["manifest"]["effects"]:
            effects.append(self._materialize_effect(effect))
        self._verify_effects(record, committed=False)
        if record["state"] != STATE_MATERIALIZED:
            record["state"] = STATE_MATERIALIZED
            record["materialized_at"] = _utc_now()
            self._write_record(record)
        return {
            "transaction_id": record["transaction_id"],
            "state": record["state"],
            "effects": effects,
            "manifest_sha256": record["manifest_sha256"],
        }

    @trust_anchored
    def commit(
        self,
        transaction_id: str,
        request: Any | None = None,
        resolved_context: Any | None = None,
    ) -> dict[str, Any]:
        """Mark a materialized transaction committed after re-verifying bytes."""

        record = self._read_record(transaction_id)
        self._assert_optional_identity(record, request, resolved_context)
        if record["state"] == STATE_COMMITTED:
            return self.verify_committed(transaction_id, request=request, resolved_context=resolved_context)
        if record["state"] == STATE_PLANNED:
            self.materialize(transaction_id, request=request, resolved_context=resolved_context)
            record = self._read_record(transaction_id)
        if record["state"] != STATE_MATERIALIZED:
            raise DurableMutationError("DURABLE_MUTATION_STATE_INVALID")
        self._verify_effects(record, committed=False)
        record["state"] = STATE_COMMITTED
        record["committed_at"] = _utc_now()
        self._write_record(record)
        return self.verify_committed(transaction_id, request=request, resolved_context=resolved_context)

    @trust_anchored
    def verify_committed(
        self,
        transaction_id: str,
        request: Any | None = None,
        resolved_context: Any | None = None,
    ) -> dict[str, Any]:
        """Re-hash current files from the committed manifest; never trust a receipt."""

        record = self._read_record(transaction_id)
        self._assert_optional_identity(record, request, resolved_context)
        if record["state"] != STATE_COMMITTED:
            raise DurableMutationError("DURABLE_MUTATION_NOT_COMMITTED")
        effects = self._verify_effects(record, committed=True)
        return {
            "transaction_id": record["transaction_id"],
            "state": record["state"],
            "effects": effects,
            "manifest_sha256": record["manifest_sha256"],
            "request_sha256": record["request_sha256"],
            "resolved_context_sha256": record["resolved_context_sha256"],
        }

    @trust_anchored
    def recover(self) -> dict[str, Any]:
        """Scan all journals and finish safe *file* effects for non-commits.

        Metadata is intentionally not committed here.  The caller owns that
        second resource and must reconcile it before calling ``commit``.
        """

        self._ensure_directory(self.transactions_root, "JOURNAL_ROOT")
        self._flush_directory_strict(self.transactions_root)
        recovered: list[str] = []
        committed: list[str] = []
        for entry in sorted(self.transactions_root.iterdir(), key=lambda value: value.name):
            if is_reparse_point(entry):
                raise DurableMutationError("DURABLE_MUTATION_JOURNAL_REPARSE_POINT")
            if not entry.is_file() or entry.suffix != ".json":
                continue
            transaction_id = entry.stem
            self._validate_transaction_id(transaction_id)
            record = self._read_record(transaction_id)
            if record["state"] == STATE_COMMITTED:
                self._verify_effects(record, committed=True)
                committed.append(transaction_id)
            else:
                self.materialize(transaction_id)
                recovered.append(transaction_id)
        return {"recovered_transaction_ids": recovered, "committed_transaction_ids": committed}

    @trust_anchored
    def get_transaction(self, transaction_id: str) -> dict[str, Any]:
        """Return a validated copy of a transaction for caller reconciliation."""

        return copy.deepcopy(self._read_record(transaction_id))

    @trust_anchored
    def transaction_exists(self, transaction_id: str) -> bool:
        transaction_id = self._validate_transaction_id(transaction_id)
        path = self._journal_path(transaction_id)
        if is_reparse_point(path):
            raise DurableMutationError("DURABLE_MUTATION_JOURNAL_REPARSE_POINT")
        return path.is_file()

    @trust_anchored
    def transaction_ids(self) -> list[str]:
        """Return validated transaction IDs without exposing raw journal bytes."""
        self._ensure_directory(self.transactions_root, "JOURNAL_ROOT")
        ids: list[str] = []
        for entry in sorted(self.transactions_root.iterdir(), key=lambda value: value.name):
            if is_reparse_point(entry):
                raise DurableMutationError("DURABLE_MUTATION_JOURNAL_REPARSE_POINT")
            if not entry.is_file():
                raise DurableMutationError("DURABLE_MUTATION_JOURNAL_ENTRY_INVALID")
            if entry.suffix != ".json":
                continue
            transaction_id = self._validate_transaction_id(entry.stem)
            self._read_record(transaction_id)
            ids.append(transaction_id)
        return ids

    # A short alias makes diagnostics/recovery code pleasant without exposing
    # unvalidated journal bytes.
    transaction = get_transaction

    @contextmanager
    def _operation_trust_anchor(self):
        anchor_root = self.control_root.parent
        with self._pin_directory_chain(anchor_root, self.transactions_root):
            if self._root_bindings() != self.root_bindings:
                raise DurableMutationError("DURABLE_MUTATION_CURRENT_ROOT_BINDING_MISMATCH")
            yield
            if self._root_bindings() != self.root_bindings:
                raise DurableMutationError("DURABLE_MUTATION_CURRENT_ROOT_BINDING_MISMATCH")

    @contextmanager
    def _transaction_guard(self, transaction_id: str):
        transaction_id = self._validate_transaction_id(transaction_id)
        if os.name == "nt":
            from ctypes import wintypes
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            create_mutex = kernel32.CreateMutexW
            create_mutex.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
            create_mutex.restype = wintypes.HANDLE
            wait = kernel32.WaitForSingleObject
            wait.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            wait.restype = wintypes.DWORD
            name_material = os.path.normcase(str(self.control_root)) + "|" + transaction_id
            name = "Local\\IranLegalDurableMutation-" + hashlib.sha256(name_material.encode("utf-8")).hexdigest()
            handle = create_mutex(None, False, name)
            if not handle:
                raise DurableMutationError(f"DURABLE_MUTATION_TRANSACTION_MUTEX_CREATE_FAILED:{ctypes.get_last_error()}")
            result = wait(handle, 15000)
            if result not in {0x00000000, 0x00000080}:  # OBJECT_0 or ABANDONED
                kernel32.CloseHandle(handle)
                raise DurableMutationError("DURABLE_MUTATION_TRANSACTION_LOCK_TIMEOUT")
            try:
                yield
            finally:
                kernel32.ReleaseMutex(handle)
                kernel32.CloseHandle(handle)
            return

        lock_path = self.transactions_root / ("." + transaction_id + ".lock")
        self._ensure_directory(self.transactions_root, "JOURNAL_ROOT")
        with self._pin_directory_chain(self.control_root, self.transactions_root):
            flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(str(lock_path), flags, 0o600)
        try:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

    # ---- Record validation and persistence -------------------------

    def _read_record(self, transaction_id: str) -> dict[str, Any]:
        transaction_id = self._validate_transaction_id(transaction_id)
        self._flush_directory_strict(self.transactions_root)
        journal_path = self._journal_path(transaction_id)
        self._assert_regular_file(journal_path, "JOURNAL")
        try:
            value = json.loads(journal_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise DurableMutationError("DURABLE_MUTATION_JOURNAL_INVALID") from exc
        if not isinstance(value, dict):
            raise DurableMutationError("DURABLE_MUTATION_JOURNAL_INVALID")
        self._validate_record(value, transaction_id)
        return value

    def _write_record(self, record: dict[str, Any]) -> None:
        transaction_id = self._validate_transaction_id(str(record.get("transaction_id") or ""))
        self._validate_record(record, transaction_id)
        rank = {STATE_PLANNED: 0, STATE_MATERIALIZED: 1, STATE_COMMITTED: 2}
        with self._transaction_guard(transaction_id):
            path = self._journal_path(transaction_id)
            if path.exists() or is_reparse_point(path):
                current = self._read_record(transaction_id)
                self._assert_replay_identity(
                    current, record["request"], record["request_sha256"],
                    record["resolved_context"], record["resolved_context_sha256"],
                    record["manifest"], record["manifest_sha256"],
                )
                if current.get("root_bindings_sha256") != record.get("root_bindings_sha256"):
                    raise DurableMutationError("DURABLE_MUTATION_ROOT_BINDING_MISMATCH")
                current_rank = rank[current["state"]]
                proposed_rank = rank[record["state"]]
                if proposed_rank <= current_rank:
                    return
                if proposed_rank != current_rank + 1:
                    raise DurableMutationError("DURABLE_MUTATION_STATE_TRANSITION_INVALID")
                self._atomic_json(path, record, "JOURNAL")
                return
            self._atomic_json_create(path, record, "JOURNAL")

    def _validate_record(self, record: dict[str, Any], expected_transaction_id: str) -> None:
        if self._root_bindings() != self.root_bindings:
            raise DurableMutationError("DURABLE_MUTATION_CURRENT_ROOT_BINDING_MISMATCH")
        if record.get("schema_version") != JOURNAL_SCHEMA_VERSION:
            raise DurableMutationError("DURABLE_MUTATION_JOURNAL_SCHEMA_INVALID")
        transaction_id = self._validate_transaction_id(record.get("transaction_id"))
        if expected_transaction_id and transaction_id != expected_transaction_id:
            raise DurableMutationError("DURABLE_MUTATION_JOURNAL_ID_MISMATCH")
        if record.get("state") not in _STATES:
            raise DurableMutationError("DURABLE_MUTATION_STATE_INVALID")
        if "request" not in record or "resolved_context" not in record or "manifest" not in record:
            raise DurableMutationError("DURABLE_MUTATION_JOURNAL_FIELDS_MISSING")
        if canonical_sha256(record.get("root_bindings")) != self._normalise_sha(record.get("root_bindings_sha256")):
            raise DurableMutationError("DURABLE_MUTATION_ROOT_BINDING_HASH_MISMATCH")
        if record.get("root_bindings_sha256") != self.root_bindings_sha256 or record.get("root_bindings") != self.root_bindings:
            raise DurableMutationError("DURABLE_MUTATION_ROOT_BINDING_MISMATCH")
        if canonical_sha256(record["request"]) != self._normalise_sha(record.get("request_sha256")):
            raise DurableMutationError("DURABLE_MUTATION_REQUEST_HASH_MISMATCH")
        if canonical_sha256(record["resolved_context"]) != self._normalise_sha(record.get("resolved_context_sha256")):
            raise DurableMutationError("DURABLE_MUTATION_CONTEXT_HASH_MISMATCH")
        self._validate_manifest(record["manifest"])
        if canonical_sha256(record["manifest"]) != self._normalise_sha(record.get("manifest_sha256")):
            raise DurableMutationError("DURABLE_MUTATION_MANIFEST_HASH_MISMATCH")

    def _validate_manifest(self, manifest: Any) -> None:
        if not isinstance(manifest, dict) or manifest.get("schema_version") != MANIFEST_SCHEMA_VERSION:
            raise DurableMutationError("DURABLE_MUTATION_MANIFEST_INVALID")
        effects = manifest.get("effects")
        if not isinstance(effects, list) or len(effects) != 1:
            raise DurableMutationError("DURABLE_MUTATION_MANIFEST_EFFECTS_INVALID")
        seen: set[str] = set()
        for effect in effects:
            if not isinstance(effect, dict) or effect.get("kind") != "FILE_MATERIALIZATION_V1":
                raise DurableMutationError("DURABLE_MUTATION_EFFECT_INVALID")
            effect_id = self._validate_effect_id(effect.get("effect_id"))
            if effect_id in seen:
                raise DurableMutationError("DURABLE_MUTATION_EFFECT_DUPLICATE")
            seen.add(effect_id)
            source = effect.get("source")
            destination = effect.get("destination")
            if not isinstance(source, dict) or not isinstance(destination, dict):
                raise DurableMutationError("DURABLE_MUTATION_EFFECT_PATH_INVALID")
            self._validate_effect_root_path(source, self.source_roots, "SOURCE")
            self._validate_effect_root_path(destination, self.managed_roots, "DESTINATION")
            expected_sha = self._normalise_sha(effect.get("sha256"))
            expected_size = self._normalise_size(effect.get("size_bytes"), None)
            if self._normalise_sha(source.get("sha256")) != expected_sha:
                raise DurableMutationError("DURABLE_MUTATION_EFFECT_HASH_INVALID")
            if self._normalise_size(source.get("size_bytes"), None) != expected_size:
                raise DurableMutationError("DURABLE_MUTATION_EFFECT_SIZE_INVALID")

    def _validate_effect_root_path(self, value: dict[str, Any], roots: Mapping[str, Path], kind: str) -> None:
        root_id = value.get("root_id")
        if not isinstance(root_id, str) or root_id not in roots:
            raise DurableMutationError(f"DURABLE_MUTATION_{kind}_ROOT_INVALID")
        rel = value.get("relative_path")
        if not isinstance(rel, str):
            raise DurableMutationError(f"DURABLE_MUTATION_{kind}_PATH_INVALID")
        self._path_under_root(roots[root_id], rel, kind)

    def _assert_replay_identity(
        self,
        record: dict[str, Any],
        request: Any,
        request_sha: str,
        context: Any,
        context_sha: str,
        manifest: dict[str, Any],
        manifest_sha: str,
    ) -> None:
        if record.get("request_sha256") != request_sha or canonical_sha256(record.get("request")) != request_sha:
            raise DurableMutationError("DURABLE_MUTATION_TRANSACTION_REQUEST_MISMATCH")
        if record.get("resolved_context_sha256") != context_sha or canonical_sha256(record.get("resolved_context")) != context_sha:
            raise DurableMutationError("DURABLE_MUTATION_TRANSACTION_CONTEXT_MISMATCH")
        if record.get("manifest_sha256") != manifest_sha or canonical_sha256(record.get("manifest")) != manifest_sha or record.get("manifest") != manifest:
            raise DurableMutationError("DURABLE_MUTATION_TRANSACTION_MANIFEST_MISMATCH")

    def _assert_optional_identity(self, record: dict[str, Any], request: Any | None, context: Any | None) -> None:
        if request is not None and canonical_sha256(request) != record["request_sha256"]:
            raise DurableMutationError("DURABLE_MUTATION_TRANSACTION_REQUEST_MISMATCH")
        if context is not None and canonical_sha256(context) != record["resolved_context_sha256"]:
            raise DurableMutationError("DURABLE_MUTATION_TRANSACTION_CONTEXT_MISMATCH")

    # ---- Effect materialization ------------------------------------

    def _materialize_effect(self, effect: dict[str, Any]) -> dict[str, Any]:
        source = effect["source"]
        destination = effect["destination"]
        expected_sha = self._normalise_sha(effect["sha256"])
        expected_size = self._normalise_size(effect["size_bytes"], None)
        source_path = self._path_under_root(self.source_roots[source["root_id"]], source["relative_path"], "SOURCE")
        destination_path = self._path_under_root(self.managed_roots[destination["root_id"]], destination["relative_path"], "DESTINATION")

        existing = self._validate_destination_path(destination_path, create_parent=True)
        if existing:
            self._verify_existing_destination(destination_path, expected_sha, expected_size)
            return self._effect_result(effect, destination_path, reused=True)

        # Re-authenticate immediately before use.  A journal is not authority
        # to use changed bytes from an otherwise trusted source path.
        self._authenticate_source(source_path, expected_sha, expected_size)
        self._copy_to_destination(source_path, destination_path, expected_sha, expected_size)
        self._verify_file(destination_path, expected_sha, expected_size, "DESTINATION")
        return self._effect_result(effect, destination_path, reused=False)

    def _verify_effects(self, record: dict[str, Any], *, committed: bool) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for effect in record["manifest"]["effects"]:
            destination = effect["destination"]
            path = self._path_under_root(self.managed_roots[destination["root_id"]], destination["relative_path"], "DESTINATION")
            try:
                self._verify_file(path, self._normalise_sha(effect["sha256"]), self._normalise_size(effect["size_bytes"], None), "DESTINATION")
            except DurableMutationError as exc:
                if committed:
                    raise DurableMutationError("DURABLE_MUTATION_COMMITTED_EFFECT_TAMPERED") from exc
                raise
            results.append(self._effect_result(effect, path, reused=True))
        return results

    def _effect_result(self, effect: dict[str, Any], destination_path: Path, *, reused: bool) -> dict[str, Any]:
        return {
            "effect_id": effect["effect_id"],
            "destination_path": str(destination_path),
            "sha256": effect["sha256"],
            "size_bytes": effect["size_bytes"],
            "reused": reused,
        }

    def _copy_to_destination(self, source: Path, destination: Path, expected_sha: str, expected_size: int) -> None:
        parent = destination.parent
        destination_root = self._containing_root(destination, self.managed_roots)
        source_root = self._containing_root(source, self.source_roots)
        self._ensure_directory_under_root_safe(destination_root, parent)
        temp = parent / ("." + destination.name + ".durable-tmp-" + uuid.uuid4().hex)
        digest = hashlib.sha256()
        total = 0
        fd: int | None = None
        with self._pin_directory_chain(source_root, source.parent), self._pin_directory_chain(destination_root, parent):
            self._validate_destination_path(destination, create_parent=False)
            self._assert_regular_file(source, "SOURCE")
            if is_reparse_point(temp):
                raise DurableMutationError("DURABLE_MUTATION_DESTINATION_REPARSE_POINT")
            try:
                fd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with source.open("rb") as source_file, os.fdopen(fd, "wb", closefd=True) as destination_file:
                    fd = None
                    while True:
                        chunk = source_file.read(1024 * 1024)
                        if not chunk:
                            break
                        total += len(chunk)
                        digest.update(chunk)
                        destination_file.write(chunk)
                    destination_file.flush()
                    os.fsync(destination_file.fileno())
                if total != expected_size or digest.hexdigest() != expected_sha:
                    raise DurableMutationError("DURABLE_MUTATION_SOURCE_AUTHENTICATION_FAILED")
                self._verify_file(temp, expected_sha, expected_size, "DESTINATION_TEMP")
                if self._validate_destination_path(destination, create_parent=False):
                    self._verify_existing_destination(destination, expected_sha, expected_size)
                    return
                try:
                    os.link(temp, destination)
                except FileExistsError:
                    self._verify_existing_destination(destination, expected_sha, expected_size)
                    return
                except OSError as exc:
                    raise DurableMutationError("DURABLE_MUTATION_DESTINATION_PUBLISH_FAILED") from exc
                self._flush_directory_strict(parent)
            finally:
                if fd is not None:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
                self._remove_own_temp(temp)

    @staticmethod
    def _same_or_below(path: Path, root: Path) -> bool:
        try:
            path.relative_to(root)
            return True
        except ValueError:
            return False

    def _root_descriptor(self, path: Path) -> dict[str, Any]:
        self._assert_existing_directory(path, "ROOT_BINDING")
        info = os.stat(path, follow_symlinks=False)
        return {
            "path": os.path.normcase(str(self._absolute_path(path))),
            "st_dev": int(info.st_dev),
            "st_ino": int(info.st_ino),
        }

    def _root_bindings(self) -> dict[str, Any]:
        return {
            "control": self._root_descriptor(self.control_root),
            "managed": {key: self._root_descriptor(value) for key, value in sorted(self.managed_roots.items())},
            "source": {key: self._root_descriptor(value) for key, value in sorted(self.source_roots.items())},
        }

    def _validate_reserved_root_relationships(self) -> None:
        for root in self.source_roots.values():
            if self._same_or_below(root, self.control_root) or self._same_or_below(self.control_root, root):
                raise DurableMutationError("DURABLE_MUTATION_CONTROL_SOURCE_ROOT_OVERLAP")

    def _assert_destination_not_reserved(self, path: Path) -> None:
        candidate = self._absolute_path(path)
        if self._same_or_below(candidate, self.control_root):
            raise DurableMutationError("DURABLE_MUTATION_DESTINATION_CONTROL_PATH")
        for source_root in self.source_roots.values():
            if self._same_or_below(candidate, source_root):
                raise DurableMutationError("DURABLE_MUTATION_DESTINATION_SOURCE_PATH")

    def _containing_root(self, path: Path, roots: Mapping[str, Path]) -> Path:
        candidate = self._absolute_path(path)
        matches = [root for root in roots.values() if self._same_or_below(candidate, root)]
        if not matches:
            raise DurableMutationError("DURABLE_MUTATION_CONFIGURED_ROOT_NOT_FOUND")
        return max(matches, key=lambda value: len(value.parts))

    def _ensure_directory_under_root_safe(self, root: Path, directory: Path) -> None:
        root = self._absolute_path(root)
        directory = self._absolute_path(directory)
        try:
            relative = directory.relative_to(root)
        except ValueError as exc:
            raise DurableMutationError("DURABLE_MUTATION_DIRECTORY_PATH_ESCAPE") from exc
        handles: list[Any] = []
        current = root
        try:
            self._assert_existing_directory(root, "DIRECTORY_ROOT")
            if os.name == "nt":
                handles.append(self._open_windows_directory_handle(root, for_flush=False))
            else:
                flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
                handles.append(os.open(str(root), flags))
            for part in relative.parts:
                child = current / part
                if not child.exists() and not is_reparse_point(child):
                    try:
                        os.mkdir(child)
                    except FileExistsError:
                        pass
                    except OSError as exc:
                        raise DurableMutationError("DURABLE_MUTATION_DESTINATION_PARENT_CREATE_FAILED") from exc
                    self._flush_directory_strict(current)
                self._assert_existing_directory(child, "DESTINATION_PARENT")
                if os.name == "nt":
                    handles.append(self._open_windows_directory_handle(child, for_flush=False))
                else:
                    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
                    handles.append(os.open(str(child), flags))
                current = child
        finally:
            for handle in reversed(handles):
                if os.name == "nt":
                    ctypes.windll.kernel32.CloseHandle(handle)
                else:
                    os.close(handle)

    @contextmanager
    def _pin_directory_chain(self, root: Path, directory: Path):
        root = self._absolute_path(root)
        directory = self._absolute_path(directory)
        try:
            relative = directory.relative_to(root)
        except ValueError as exc:
            raise DurableMutationError("DURABLE_MUTATION_PIN_PATH_ESCAPE") from exc
        paths = [root]
        current = root
        for part in relative.parts:
            current = current / part
            paths.append(current)
        handles: list[Any] = []
        try:
            for path in paths:
                self._assert_existing_directory(path, "PIN_DIRECTORY")
                if os.name == "nt":
                    handles.append(self._open_windows_directory_handle(path, for_flush=False))
                else:
                    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
                    fd = os.open(str(path), flags)
                    if not stat.S_ISDIR(os.fstat(fd).st_mode):
                        os.close(fd)
                        raise DurableMutationError("DURABLE_MUTATION_PIN_NOT_DIRECTORY")
                    handles.append(fd)
            yield
        finally:
            for handle in reversed(handles):
                if os.name == "nt":
                    ctypes.windll.kernel32.CloseHandle(handle)
                else:
                    os.close(handle)

    @staticmethod
    def _open_windows_directory_handle(path: Path, *, for_flush: bool):
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        create = kernel32.CreateFileW
        create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        create.restype = wintypes.HANDLE
        access = 0x80000000 | (0x40000000 if for_flush else 0)
        share = 0x00000001 | 0x00000002  # deliberately excludes FILE_SHARE_DELETE
        flags = 0x02000000 | 0x00200000  # BACKUP_SEMANTICS | OPEN_REPARSE_POINT
        handle = create(str(path), access, share, None, 3, flags, None)
        invalid = ctypes.c_void_p(-1).value
        if handle == invalid:
            raise DurableMutationError(f"DURABLE_MUTATION_DIRECTORY_HANDLE_FAILED:{ctypes.get_last_error()}")
        attrs = os.lstat(path).st_file_attributes if hasattr(os.lstat(path), "st_file_attributes") else 0
        if attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
            kernel32.CloseHandle(handle)
            raise DurableMutationError("DURABLE_MUTATION_PIN_REPARSE_POINT")
        return handle

    def _flush_directory_strict(self, path: Path) -> None:
        path = self._absolute_path(path)
        self._assert_existing_directory(path, "DURABILITY_DIRECTORY")
        if os.name == "nt":
            handle = self._open_windows_directory_handle(path, for_flush=True)
            try:
                kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
                if not kernel32.FlushFileBuffers(handle):
                    raise DurableMutationError(f"DURABLE_MUTATION_DIRECTORY_FLUSH_FAILED:{ctypes.get_last_error()}")
            finally:
                kernel32.CloseHandle(handle)
            return
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(str(path), flags)
        try:
            os.fsync(fd)
        except OSError as exc:
            raise DurableMutationError("DURABLE_MUTATION_DIRECTORY_FLUSH_FAILED") from exc
        finally:
            os.close(fd)

    # ---- Secure path and filesystem helpers ------------------------

    def _normalise_roots(
        self,
        values: Mapping[str, Path | str] | Sequence[Path | str],
        prefix: str,
    ) -> dict[str, Path]:
        if isinstance(values, Mapping):
            pairs = list(values.items())
        else:
            pairs = [(f"{prefix}{index + 1}", value) for index, value in enumerate(values)]
        roots: dict[str, Path] = {}
        for root_id, value in pairs:
            if not isinstance(root_id, str) or not _ROOT_ID_RE.fullmatch(root_id):
                raise ValueError("DURABLE_MUTATION_ROOT_ID_INVALID")
            if root_id in roots:
                raise ValueError("DURABLE_MUTATION_ROOT_ID_DUPLICATE")
            root = self._absolute_path(value)
            self._assert_existing_directory(root, "ROOT")
            roots[root_id] = root
        return roots

    @staticmethod
    def _absolute_path(value: Path | str) -> Path:
        try:
            raw = Path(value).expanduser()
        except (TypeError, ValueError) as exc:
            raise ValueError("DURABLE_MUTATION_PATH_INVALID") from exc
        return Path(os.path.abspath(str(raw)))

    def _resolve_plan_path(
        self,
        *,
        roots: Mapping[str, Path],
        root_id: str | None,
        relative_path: Path | str | None,
        absolute_path: Path | str | None,
        kind: str,
    ) -> tuple[str, str]:
        if absolute_path is not None:
            if root_id is not None or relative_path is not None:
                raise ValueError(f"DURABLE_MUTATION_{kind}_PATH_AMBIGUOUS")
            candidate = self._absolute_path(absolute_path)
            candidates: list[tuple[int, str, str]] = []
            for candidate_root_id, root in roots.items():
                try:
                    relative = candidate.relative_to(root)
                except ValueError:
                    continue
                normalized = self._normalise_relative(relative, kind)
                candidates.append((len(root.parts), candidate_root_id, normalized))
            if not candidates:
                raise ValueError(f"DURABLE_MUTATION_{kind}_PATH_ESCAPE")
            _, selected_root_id, selected_relative = max(candidates, key=lambda value: value[0])
            self._path_under_root(roots[selected_root_id], selected_relative, kind)
            return selected_root_id, selected_relative
        if not isinstance(root_id, str) or root_id not in roots:
            raise ValueError(f"DURABLE_MUTATION_{kind}_ROOT_INVALID")
        if relative_path is None:
            raise ValueError(f"DURABLE_MUTATION_{kind}_PATH_REQUIRED")
        normalized = self._normalise_relative(relative_path, kind)
        self._path_under_root(roots[root_id], normalized, kind)
        return root_id, normalized

    def _path_under_root(self, root: Path, relative_path: Path | str, kind: str) -> Path:
        normalized = self._normalise_relative(relative_path, kind)
        self._assert_existing_directory(root, f"{kind}_ROOT")
        candidate = root.joinpath(*Path(normalized).parts)
        candidate = self._absolute_path(candidate)
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise DurableMutationError(f"DURABLE_MUTATION_{kind}_PATH_ESCAPE") from exc
        self._assert_no_reparse_traversal(candidate, f"{kind}_PATH")
        if kind == "DESTINATION":
            self._assert_destination_not_reserved(candidate)
        return candidate

    @staticmethod
    def _normalise_relative(value: Path | str, kind: str) -> str:
        try:
            path = Path(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"DURABLE_MUTATION_{kind}_PATH_INVALID") from exc
        if path.is_absolute() or path.drive or path.root or not path.parts:
            raise ValueError(f"DURABLE_MUTATION_{kind}_PATH_ESCAPE")
        raw = str(value).replace("\\", "/")
        if raw.startswith("/") or raw.startswith("//") or re.match(r"^[A-Za-z]:", raw):
            raise ValueError(f"DURABLE_MUTATION_{kind}_PATH_ESCAPE")
        if any(part in {"", ".", ".."} for part in path.parts):
            raise ValueError(f"DURABLE_MUTATION_{kind}_PATH_ESCAPE")
        return Path(*path.parts).as_posix()

    def _assert_no_reparse_traversal(self, path: Path, label: str) -> None:
        raw = self._absolute_path(path)
        anchor = Path(raw.anchor)
        current = anchor
        parts = raw.parts
        start = 1 if raw.anchor else 0
        for part in parts[start:]:
            current = current / part
            if is_reparse_point(current):
                raise DurableMutationError(f"DURABLE_MUTATION_{label}_REPARSE_POINT")
            try:
                info = os.lstat(current)
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise DurableMutationError(f"DURABLE_MUTATION_{label}_UNREADABLE") from exc
            if current != raw and not stat.S_ISDIR(info.st_mode):
                raise DurableMutationError(f"DURABLE_MUTATION_{label}_PARENT_NOT_DIRECTORY")

    def _ensure_directory(self, path: Path, label: str) -> None:
        raw = self._absolute_path(path)
        anchor = Path(raw.anchor)
        current = anchor
        parts = raw.parts
        start = 1 if raw.anchor else 0
        for part in parts[start:]:
            current = current / part
            if is_reparse_point(current):
                raise DurableMutationError(f"DURABLE_MUTATION_{label}_REPARSE_POINT")
            try:
                info = os.lstat(current)
            except FileNotFoundError:
                try:
                    os.mkdir(current)
                except FileExistsError:
                    pass
                except OSError as exc:
                    raise DurableMutationError(f"DURABLE_MUTATION_{label}_CREATE_FAILED") from exc
                if is_reparse_point(current):
                    raise DurableMutationError(f"DURABLE_MUTATION_{label}_REPARSE_POINT")
                try:
                    info = os.lstat(current)
                except OSError as exc:
                    raise DurableMutationError(f"DURABLE_MUTATION_{label}_CREATE_FAILED") from exc
            except OSError as exc:
                raise DurableMutationError(f"DURABLE_MUTATION_{label}_UNREADABLE") from exc
            if not stat.S_ISDIR(info.st_mode):
                raise DurableMutationError(f"DURABLE_MUTATION_{label}_NOT_DIRECTORY")

    def _assert_existing_directory(self, path: Path, label: str) -> None:
        self._assert_no_reparse_traversal(path, label)
        try:
            info = os.lstat(path)
        except OSError as exc:
            raise DurableMutationError(f"DURABLE_MUTATION_{label}_MISSING") from exc
        if not stat.S_ISDIR(info.st_mode):
            raise DurableMutationError(f"DURABLE_MUTATION_{label}_NOT_DIRECTORY")

    def _assert_regular_file(self, path: Path, label: str) -> None:
        self._assert_no_reparse_traversal(path, label)
        if is_reparse_point(path):
            raise DurableMutationError(f"DURABLE_MUTATION_{label}_REPARSE_POINT")
        try:
            info = os.lstat(path)
        except OSError as exc:
            raise DurableMutationError(f"DURABLE_MUTATION_{label}_MISSING") from exc
        if not stat.S_ISREG(info.st_mode):
            raise DurableMutationError(f"DURABLE_MUTATION_{label}_NOT_REGULAR_FILE")

    def _validate_destination_path(self, path: Path, *, create_parent: bool) -> bool:
        if create_parent:
            root = self._containing_root(path, self.managed_roots)
            self._ensure_directory_under_root_safe(root, path.parent)
        else:
            self._assert_no_reparse_traversal(path, "DESTINATION")
        if is_reparse_point(path):
            raise DurableMutationError("DURABLE_MUTATION_DESTINATION_REPARSE_POINT")
        try:
            info = os.lstat(path)
        except FileNotFoundError:
            return False
        except OSError as exc:
            raise DurableMutationError("DURABLE_MUTATION_DESTINATION_UNREADABLE") from exc
        if not stat.S_ISREG(info.st_mode):
            raise DurableMutationError("DURABLE_MUTATION_DESTINATION_CONFLICT")
        return True

    def _authenticate_source(self, path: Path, expected_sha: str, expected_size: int) -> None:
        self._verify_file(path, expected_sha, expected_size, "SOURCE")

    def _verify_existing_destination(self, path: Path, expected_sha: str, expected_size: int) -> None:
        try:
            self._verify_file(path, expected_sha, expected_size, "DESTINATION")
        except DurableMutationError as exc:
            raise DurableMutationError("DURABLE_MUTATION_DESTINATION_CONFLICT") from exc

    def _verify_file(self, path: Path, expected_sha: str, expected_size: int, label: str) -> None:
        self._assert_regular_file(path, label)
        try:
            before = os.stat(path)
        except OSError as exc:
            raise DurableMutationError(f"DURABLE_MUTATION_{label}_MISSING") from exc
        if before.st_size != expected_size:
            raise DurableMutationError(f"DURABLE_MUTATION_{label}_SIZE_MISMATCH")
        digest = hashlib.sha256()
        try:
            with path.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
            after = os.stat(path)
        except OSError as exc:
            raise DurableMutationError(f"DURABLE_MUTATION_{label}_UNREADABLE") from exc
        if after.st_size != expected_size or (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
            raise DurableMutationError(f"DURABLE_MUTATION_{label}_CHANGED_DURING_READ")
        if digest.hexdigest() != expected_sha:
            raise DurableMutationError(f"DURABLE_MUTATION_{label}_HASH_MISMATCH")

    def _journal_path(self, transaction_id: str) -> Path:
        transaction_id = self._validate_transaction_id(transaction_id)
        self._ensure_directory(self.transactions_root, "JOURNAL_ROOT")
        path = self.transactions_root / (transaction_id + ".json")
        self._assert_no_reparse_traversal(path, "JOURNAL")
        if is_reparse_point(path):
            raise DurableMutationError("DURABLE_MUTATION_JOURNAL_REPARSE_POINT")
        return path

    def _atomic_json_create(self, path: Path, data: Any, label: str) -> None:
        payload = canonical_json_bytes(data) + b"\n"
        with self._pin_directory_chain(self.control_root, path.parent):
            self._assert_no_reparse_traversal(path, label)
            if path.exists() or is_reparse_point(path):
                raise DurableMutationError(f"DURABLE_MUTATION_{label}_CREATE_CONFLICT")
            fd: int | None = None
            try:
                fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb", closefd=True) as handle:
                    fd = None
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
                self._flush_directory_strict(path.parent)
            except Exception:
                if fd is not None:
                    os.close(fd)
                raise

    def _atomic_json(self, path: Path, data: Any, label: str) -> None:
        self._ensure_directory(path.parent, label + "_PARENT")
        payload = canonical_json_bytes(data) + b"\n"
        temp = path.parent / ("." + path.name + ".tmp-" + uuid.uuid4().hex)
        fd: int | None = None
        with self._pin_directory_chain(self.control_root, path.parent):
            self._assert_no_reparse_traversal(path, label)
            if is_reparse_point(path):
                raise DurableMutationError(f"DURABLE_MUTATION_{label}_REPARSE_POINT")
            try:
                fd = os.open(str(temp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb", closefd=True) as handle:
                    fd = None
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
                if is_reparse_point(path):
                    raise DurableMutationError(f"DURABLE_MUTATION_{label}_REPARSE_POINT")
                os.replace(temp, path)
                self._flush_directory_strict(path.parent)
            finally:
                if fd is not None:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
                self._remove_own_temp(temp)

    @staticmethod
    def _remove_own_temp(path: Path) -> None:
        try:
            if is_reparse_point(path):
                return
            info = os.lstat(path)
            if stat.S_ISREG(info.st_mode):
                os.unlink(path)
        except FileNotFoundError:
            pass
        except OSError:
            # A failed cleanup never permits a destination overwrite.  The
            # unique temp is inert and can be inspected by an operator.
            pass

    @staticmethod
    def _validate_transaction_id(value: Any) -> str:
        if not isinstance(value, str) or not _TRANSACTION_ID_RE.fullmatch(value):
            raise ValueError("DURABLE_MUTATION_TRANSACTION_ID_INVALID")
        return value

    @staticmethod
    def _validate_effect_id(value: Any) -> str:
        if not isinstance(value, str) or not _EFFECT_ID_RE.fullmatch(value):
            raise ValueError("DURABLE_MUTATION_EFFECT_ID_INVALID")
        return value

    @staticmethod
    def _normalise_sha(value: Any) -> str:
        if not isinstance(value, str) or not _SHA256_RE.fullmatch(value.casefold()):
            raise ValueError("DURABLE_MUTATION_SHA256_INVALID")
        return value.casefold()

    @staticmethod
    def _normalise_size(primary: Any, alternate: Any) -> int:
        if primary is None:
            primary = alternate
        elif alternate is not None and primary != alternate:
            raise ValueError("DURABLE_MUTATION_SIZE_AMBIGUOUS")
        if isinstance(primary, bool) or not isinstance(primary, int) or primary < 0:
            raise ValueError("DURABLE_MUTATION_SIZE_INVALID")
        return primary
