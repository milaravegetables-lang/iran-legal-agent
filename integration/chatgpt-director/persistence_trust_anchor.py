from __future__ import annotations

import ctypes
import hashlib
import json
import os
import stat
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

POLICY_SCHEMA_VERSION = 2
POLICY_MODE = "DURABLE_INGEST_V1"


class PersistenceTrustError(RuntimeError):
    pass


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _is_reparse(path: Path) -> bool:
    try:
        info = os.lstat(path)
    except OSError:
        return False
    attrs = getattr(info, "st_file_attributes", 0)
    return stat.S_ISLNK(info.st_mode) or bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))

def _flush_directory(path: Path) -> None:
    if os.name == "nt":
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        create = kernel32.CreateFileW
        create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        create.restype = wintypes.HANDLE
        handle = create(str(path), 0xC0000000, 0x00000001 | 0x00000002, None, 3, 0x02000000 | 0x00200000, None)
        if handle == ctypes.c_void_p(-1).value:
            raise PersistenceTrustError(f"PERSISTENCE_TRUST_DIRECTORY_HANDLE_FAILED:{ctypes.get_last_error()}")
        try:
            if not kernel32.FlushFileBuffers(handle):
                raise PersistenceTrustError(f"PERSISTENCE_TRUST_DIRECTORY_FLUSH_FAILED:{ctypes.get_last_error()}")
        finally:
            kernel32.CloseHandle(handle)
        return
    fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def _pin_directory(path: Path):
    if _is_reparse(path):
        raise PersistenceTrustError("PERSISTENCE_TRUST_PIN_REPARSE_POINT")
    if os.name == "nt":
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        create = kernel32.CreateFileW
        create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        create.restype = wintypes.HANDLE
        handle = create(str(path), 0x80000000, 0x00000001 | 0x00000002, None, 3, 0x02000000 | 0x00200000, None)
        if handle == ctypes.c_void_p(-1).value:
            raise PersistenceTrustError(f"PERSISTENCE_TRUST_PIN_HANDLE_FAILED:{ctypes.get_last_error()}")
        try:
            yield
        finally:
            kernel32.CloseHandle(handle)
        return
    fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        yield
    finally:
        os.close(fd)

def _read_json(path: Path) -> dict[str, Any]:
    if _is_reparse(path):
        raise PersistenceTrustError("PERSISTENCE_TRUST_POLICY_REPARSE_POINT")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PersistenceTrustError("PERSISTENCE_TRUST_POLICY_INVALID") from exc
    if not isinstance(value, dict):
        raise PersistenceTrustError("PERSISTENCE_TRUST_POLICY_INVALID")
    return value


def _replace_json(path: Path, value: dict[str, Any]) -> None:
    if _is_reparse(path):
        raise PersistenceTrustError("PERSISTENCE_TRUST_RECEIPT_STORE_REPARSE_POINT")
    tmp = path.with_name(path.name + ".trust-tmp-" + os.urandom(8).hex())
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8") + b"\n"
    with _pin_directory(path.parent):
        try:
            fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb", closefd=True) as handle:
                handle.write(payload); handle.flush(); os.fsync(handle.fileno())
            os.replace(tmp, path)
            _flush_directory(path.parent)
        finally:
            try:
                tmp.unlink()
            except FileNotFoundError:
                pass

class IngestDurabilityPolicy:
    def __init__(self, root: Path, receipts_path: Path, durable_root: Path) -> None:
        self.root = Path(os.path.abspath(str(root)))
        self.receipts_path = Path(receipts_path)
        self.durable_root = Path(durable_root)
        self.path = self.root / "INGEST-DURABILITY-POLICY.json"
        self.trust_root = self.root.parent.parent / ".iran-legal-trust"
        self._ensure_trust_root()
        root_key = hashlib.sha256(os.path.normcase(str(self.root)).encode("utf-8")).hexdigest()
        self.anchor_path = self.trust_root / ("case-" + root_key + ".json")
        self._bootstrap_if_needed()
        self._policy = self._load_validated()
        self._policy_sha256 = _sha(self._policy)
        self._legacy_ids = frozenset(self._policy["legacy_committed_ingest_ids"])
        self._verify_external_anchor(allow_create=True)
        self._verify_receipt_witness(allow_repair=True)

    def _ensure_trust_root(self) -> None:
        if _is_reparse(self.root.parent.parent):
            raise PersistenceTrustError("PERSISTENCE_TRUST_PARENT_REPARSE_POINT")
        self.trust_root.mkdir(parents=False, exist_ok=True)
        if _is_reparse(self.trust_root) or not self.trust_root.is_dir():
            raise PersistenceTrustError("PERSISTENCE_TRUST_ROOT_INVALID")
        _flush_directory(self.root.parent.parent)

    def _bootstrap_if_needed(self) -> None:
        if self.path.exists() or _is_reparse(self.path):
            return
        if self.anchor_path.exists() or _is_reparse(self.anchor_path):
            raise PersistenceTrustError("PERSISTENCE_TRUST_POLICY_MISSING_WITH_EXTERNAL_ANCHOR")
        store = _read_json(self.receipts_path)
        if store.get("durability_policy_version") is not None or store.get("durability_policy_sha256") is not None:
            raise PersistenceTrustError("PERSISTENCE_TRUST_POLICY_MISSING_WITH_WITNESS")
        tx_root = self.durable_root / "transactions"
        if tx_root.exists() and any(tx_root.glob("*.json")):
            raise PersistenceTrustError("PERSISTENCE_TRUST_POLICY_MISSING_WITH_DURABLE_HISTORY")
        legacy: list[str] = []
        for row in store.get("receipts", []):
            if not isinstance(row, dict) or row.get("state") != "COMMITTED":
                continue
            if row.get("disposition") not in {"NEW_CASE", "EXISTING_CASE"}:
                continue
            ingest_id = row.get("ingest_id")
            if isinstance(ingest_id, str) and not row.get("durable_ingest_version") and not row.get("durable_transaction_id"):
                legacy.append(ingest_id)
        policy = {
            "schema_version": POLICY_SCHEMA_VERSION,
            "mode": POLICY_MODE,
            "legacy_committed_ingest_ids": sorted(set(legacy)),
            "archive_anchor_id": os.urandom(16).hex(),
            "activated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        }
        self._create_json_exclusive(self.path, policy, "POLICY")

    def _create_json_exclusive(self, path: Path, value: dict[str, Any], label: str) -> None:
        if _is_reparse(path) or _is_reparse(path.parent):
            raise PersistenceTrustError(f"PERSISTENCE_TRUST_{label}_REPARSE_POINT")
        payload = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8") + b"\n"
        with _pin_directory(path.parent):
            try:
                fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError as exc:
                raise PersistenceTrustError(f"PERSISTENCE_TRUST_{label}_CREATE_CONFLICT") from exc
            with os.fdopen(fd, "wb", closefd=True) as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            _flush_directory(path.parent)

    def _load_validated(self) -> dict[str, Any]:
        value = _read_json(self.path)
        if value.get("schema_version") != POLICY_SCHEMA_VERSION or value.get("mode") != POLICY_MODE:
            raise PersistenceTrustError("PERSISTENCE_TRUST_POLICY_SCHEMA_INVALID")
        ids = value.get("legacy_committed_ingest_ids")
        if not isinstance(ids, list) or any(not isinstance(item, str) or not item for item in ids) or len(ids) != len(set(ids)):
            raise PersistenceTrustError("PERSISTENCE_TRUST_POLICY_LEGACY_SET_INVALID")
        if ids != sorted(ids):
            raise PersistenceTrustError("PERSISTENCE_TRUST_POLICY_LEGACY_SET_INVALID")
        anchor_id = value.get("archive_anchor_id")
        if not isinstance(anchor_id, str) or len(anchor_id) != 32 or any(ch not in "0123456789abcdef" for ch in anchor_id):
            raise PersistenceTrustError("PERSISTENCE_TRUST_ARCHIVE_ANCHOR_ID_INVALID")
        return value

    def _has_durable_history(self) -> bool:
        tx_root = self.durable_root / "transactions"
        return tx_root.exists() and any(tx_root.glob("*.json"))

    def _anchor_value(self) -> dict[str, Any]:
        return {
            "schema_version": POLICY_SCHEMA_VERSION,
            "mode": POLICY_MODE,
            "case_root_path": os.path.normcase(str(self.root)),
            "archive_anchor_id": self._policy["archive_anchor_id"],
            "policy_sha256": self._policy_sha256,
        }

    def _verify_external_anchor(self, *, allow_create: bool) -> None:
        expected = self._anchor_value()
        if not self.anchor_path.exists() and not _is_reparse(self.anchor_path):
            store = _read_json(self.receipts_path)
            witness_absent = store.get("durability_policy_version") is None and store.get("durability_policy_sha256") is None
            matching = []
            for candidate in self.trust_root.glob("case-*.json"):
                try:
                    value = _read_json(candidate)
                except PersistenceTrustError:
                    if not candidate.exists() and not _is_reparse(candidate):
                        continue
                    raise
                if value.get("archive_anchor_id") == self._policy["archive_anchor_id"] and value.get("policy_sha256") == self._policy_sha256:
                    matching.append(value)
            if matching:
                if not allow_create:
                    raise PersistenceTrustError("PERSISTENCE_TRUST_EXTERNAL_ANCHOR_MISSING")
                if store.get("durability_policy_version") != POLICY_SCHEMA_VERSION or store.get("durability_policy_sha256") != self._policy_sha256:
                    raise PersistenceTrustError("PERSISTENCE_TRUST_RELOCATION_WITNESS_INVALID")
                live_other_roots = []
                for value in matching:
                    prior = value.get("case_root_path")
                    if isinstance(prior, str) and os.path.normcase(prior) != os.path.normcase(str(self.root)) and Path(prior).exists():
                        live_other_roots.append(prior)
                if live_other_roots:
                    raise PersistenceTrustError("PERSISTENCE_TRUST_ARCHIVE_CLONE_DETECTED")
                self._create_json_exclusive(self.anchor_path, expected, "EXTERNAL_ANCHOR")
                return
            if allow_create and witness_absent and not self._has_durable_history():
                self._create_json_exclusive(self.anchor_path, expected, "EXTERNAL_ANCHOR")
                return
            raise PersistenceTrustError("PERSISTENCE_TRUST_EXTERNAL_ANCHOR_MISSING")
        actual = _read_json(self.anchor_path)
        if actual != expected:
            raise PersistenceTrustError("PERSISTENCE_TRUST_EXTERNAL_ANCHOR_MISMATCH")

    def _verify_receipt_witness(self, *, allow_repair: bool) -> None:
        store = _read_json(self.receipts_path)
        version = store.get("durability_policy_version")
        witness = store.get("durability_policy_sha256")
        if version == POLICY_SCHEMA_VERSION and witness == self._policy_sha256:
            return
        if version is None and witness is None and allow_repair and not self._has_durable_history():
            self._verify_external_anchor(allow_create=False)
            store["durability_policy_version"] = POLICY_SCHEMA_VERSION
            store["durability_policy_sha256"] = self._policy_sha256
            _replace_json(self.receipts_path, store)
            return
        if version is None and witness is None:
            raise PersistenceTrustError("PERSISTENCE_TRUST_RECEIPT_WITNESS_MISSING")
        raise PersistenceTrustError("PERSISTENCE_TRUST_RECEIPT_WITNESS_MISMATCH")

    def verify(self) -> None:
        current = self._load_validated()
        if _sha(current) != self._policy_sha256 or current != self._policy:
            raise PersistenceTrustError("PERSISTENCE_TRUST_POLICY_CHANGED")
        self._verify_external_anchor(allow_create=False)
        self._verify_receipt_witness(allow_repair=False)

    def is_legacy_allowed(self, ingest_id: str) -> bool:
        self.verify()
        return ingest_id in self._legacy_ids

    @property
    def sha256(self) -> str:
        self.verify()
        return self._policy_sha256
