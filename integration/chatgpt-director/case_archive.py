from __future__ import annotations

import hashlib
import time
import json
import os
import re
import shutil
import stat
import unicodedata
import uuid
import io
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from functools import wraps
from case_ingest import DOCUMENT_CATEGORIES, PROTOCOL as INGEST_PROTOCOL, STATEMENT_VERIFICATION, validate_ingest_decision
from durable_mutation import DurableMutationStore, canonical_json_bytes, canonical_sha256
from persistence_trust_anchor import IngestDurabilityPolicy, PersistenceTrustError
from matter_durable_store import MatterTopologyStore

CASE_ID_RE = re.compile(r"^CASE-[0-9]{8}-[A-F0-9]{8}$")
LEGACY_CASE_ID_RE = re.compile(r"^CASE-(?:CIV|CRIM)-[0-9]{18}$")
SAFE_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md", ".rtf", ".png", ".jpg", ".jpeg", ".webp", ".xlsx", ".xls", ".csv", ".eml", ".msg", ".zip"}
MAX_CASES = 10_000
MAX_DOCUMENTS_PER_CASE = 1_000
MAX_DOCUMENT_BYTES = 128 * 1024 * 1024
ARCHIVE_LOCK_TIMEOUT_SECONDS = 15.0
ARCHIVE_LOCK_STALE_SECONDS = 120.0
ENTRY_TYPES = {"statement", "event", "note", "decision", "claim", "defense", "open_question", "contradiction", "currentness"}
TEXT_OBSERVABLE_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".eml", ".rtf"}
MAX_DIRECT_TEXT_BYTES = 2 * 1024 * 1024
OBSERVATION_COMPLETE = "DIRECTOR_TEXT_READ_COMPLETE"
OBSERVATION_BINARY = "DIRECTOR_BINARY_OBSERVED_REQUIRES_SPECIALIZED_AUDIT"
OBSERVATION_UNREADABLE = "DIRECTOR_TEXT_UNREADABLE"
SNAPSHOT_CAPTURE_ATTEMPTS = 3
REVIEW_UNIT_CHARS = 1000
DURABLE_INGEST_OPERATION = "CASE_INGEST_CATEGORIZED_DOCUMENT_V1"
DURABLE_INGEST_RECEIPT_VERSION = 1

# Implements REQ-ARCHIVE as a deterministic runtime requirement and fail-closed validation control.
# Implements REQ-DOCUMENT-INGEST as a deterministic runtime requirement and fail-closed validation control.
# Implements REQ-CASE-MD as a deterministic runtime requirement and fail-closed validation control.
# Implements REQ-PRIVACY as a deterministic runtime requirement and fail-closed validation control.


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def text_review_units(text: str) -> list[dict[str, Any]]:
    units=[]
    if text == "":
        chunks=[(0,0,"")]
    else:
        chunks=[(i,min(i+REVIEW_UNIT_CHARS,len(text)),text[i:i+REVIEW_UNIT_CHARS]) for i in range(0,len(text),REVIEW_UNIT_CHARS)]
    for idx,(start,end,chunk) in enumerate(chunks,1):
        units.append({"unit_id":f"U{idx:04d}","start":start,"end":end,"sha256":hashlib.sha256(chunk.encode("utf-8")).hexdigest(),"text":chunk})
    return units


def normalize_fa(value: str) -> str:
    text = unicodedata.normalize("NFKC", value or "")
    text = text.replace("ي", "ی").replace("ك", "ک").replace("ۀ", "ه").replace("ة", "ه")
    text = re.sub(r"[\u064b-\u065f\u0670\u200c\u200d]", "", text)
    text = re.sub(r"[^\w\u0600-\u06FF]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip().casefold()


def is_case_id(value: str) -> bool:
    return bool(CASE_ID_RE.fullmatch(value or "") or LEGACY_CASE_ID_RE.fullmatch(value or ""))


def is_legacy_case_id(value: str) -> bool:
    return bool(LEGACY_CASE_ID_RE.fullmatch(value or ""))


def is_reparse_point(path: Path) -> bool:
    try:
        info = os.lstat(path)
    except OSError:
        return False
    attrs = getattr(info, "st_file_attributes", 0)
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return stat.S_ISLNK(info.st_mode) or bool(attrs & reparse)


def atomic_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def safe_filename(name: str) -> str:
    base = Path(name).name
    base = re.sub(r"[<>:\"/\\|?*\x00-\x1f]", "_", base).strip(" .")
    if not base:
        base = "document"
    return base[:180]


def archive_write_locked(fn):
    @wraps(fn)
    def wrapped(self, *args, **kwargs):
        with self._write_lock():
            return fn(self, *args, **kwargs)
    return wrapped


class CaseArchive:
    def __init__(self, repo_root: Path, root: Path | None = None):
        self.repo_root = repo_root.resolve()
        if root is None:
            override = os.environ.get("IRAN_LEGAL_CASES_ROOT")
            if override:
                root = Path(override)
            else:
                local = os.environ.get("LOCALAPPDATA")
                if not local:
                    raise RuntimeError("LOCALAPPDATA_REQUIRED_FOR_CASE_ARCHIVE")
                root = Path(local) / "IranLegalProject" / "cases"
        self.root = root.expanduser().resolve()
        try:
            self.root.relative_to(self.repo_root)
            raise RuntimeError("CASE_ARCHIVE_MUST_BE_OUTSIDE_REPOSITORY")
        except ValueError:
            pass
        self.root.mkdir(parents=True, exist_ok=True)
        self.inbox_root = self.root / "INBOX"
        self.inbox_root.mkdir(parents=True, exist_ok=True)
        self.processed_root = self.inbox_root / "PROCESSED"
        self.unresolved_root = self.inbox_root / "UNRESOLVED"
        self.processed_root.mkdir(parents=True, exist_ok=True)
        self.unresolved_root.mkdir(parents=True, exist_ok=True)
        self.ingest_receipts_path = self.root / "INGEST-RECEIPTS.json"
        self.index_path = self.root / "INDEX.json"
        self.snapshots_root = self.root / ".evidence-snapshots"
        self.snapshots_root.mkdir(parents=True, exist_ok=True)
        self.snapshot_index_path = self.root / "SNAPSHOT-INDEX.json"
        self.observations_path = self.root / "OBSERVATIONS.json"
        self.retrievals_path = self.root / "RETRIEVALS.json"
        if not self.index_path.exists():
            atomic_json(self.index_path, {"schema_version": 1, "updated_at": now_iso(), "cases": []})
        if not self.snapshot_index_path.exists():
            atomic_json(self.snapshot_index_path, {"schema_version": 1, "updated_at": now_iso(), "snapshots": []})
        if not self.observations_path.exists():
            atomic_json(self.observations_path, {"schema_version": 1, "updated_at": now_iso(), "observations": []})
        if not self.retrievals_path.exists():
            atomic_json(self.retrievals_path, {"schema_version": 1, "updated_at": now_iso(), "retrievals": []})
        if not self.ingest_receipts_path.exists():
            atomic_json(self.ingest_receipts_path, {"schema_version": 1, "updated_at": now_iso(), "receipts": []})
        self._durability_policy = IngestDurabilityPolicy(
            self.root, self.ingest_receipts_path, self.root / ".durable-mutations"
        )
        self._durable = DurableMutationStore(
            self.root / ".durable-mutations",
            managed_roots={"case": self.root},
            source_roots={"snapshots": self.snapshots_root},
            recover_on_init=False,
        )
        self._recover_ingest_durable_mutations()
        self._matter_store = MatterTopologyStore(self)
        self.rebuild_index()

    @contextmanager
    def _write_lock(self):
        lock_path = self.root / ".archive-write.lock"
        token = f"{os.getpid()}-{uuid.uuid4().hex}-{time.time_ns()}"
        payload = (token + "\n" + now_iso() + "\n").encode("utf-8")
        deadline = time.monotonic() + ARCHIVE_LOCK_TIMEOUT_SECONDS
        acquired = False
        while not acquired:
            try:
                fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                try:
                    os.write(fd, payload); os.fsync(fd)
                finally:
                    os.close(fd)
                acquired = True
            except (FileExistsError, PermissionError) as exc:
                if isinstance(exc, PermissionError) and not os.access(self.root, os.W_OK):
                    raise
                try:
                    if lock_path.exists():
                        age = time.time() - lock_path.stat().st_mtime
                        if age > ARCHIVE_LOCK_STALE_SECONDS:
                            lock_path.unlink(missing_ok=True)
                            continue
                except FileNotFoundError:
                    pass
                if time.monotonic() >= deadline:
                    raise TimeoutError("CASE_ARCHIVE_WRITE_LOCK_TIMEOUT")
                time.sleep(0.02)
        try:
            yield
        finally:
            try:
                current = lock_path.read_bytes().splitlines()[0].decode("utf-8") if lock_path.exists() else None
                if current == token:
                    lock_path.unlink(missing_ok=True)
            except FileNotFoundError:
                pass

    def _durable_ingest_tx_id(self, ingest_id: str) -> str:
        return "DM-INGDOC-" + ingest_id

    def _ingest_case_id(self, ingest_id: str, snapshot_record: dict[str, Any]) -> str:
        captured = str(snapshot_record.get("captured_at") or "")[:10].replace("-", "")
        if not re.fullmatch(r"[0-9]{8}", captured):
            raise RuntimeError("INGEST_SNAPSHOT_CAPTURE_DATE_INVALID")
        suffix = hashlib.sha256((ingest_id + "|case").encode("utf-8")).hexdigest()[:8].upper()
        return f"CASE-{captured}-{suffix}"

    def _ingest_document_id(self, case_id: str, ingest_id: str) -> str:
        material = (case_id + "|" + ingest_id + "|document").encode("utf-8")
        return "DOC-" + hashlib.sha256(material).hexdigest()[:12].upper()

    def _durable_ingest_context(self, tx: dict[str, Any]) -> dict[str, Any] | None:
        context = tx.get("resolved_context")
        if not isinstance(context, dict) or context.get("application") != "CASE_INGEST_DOCUMENT":
            return None
        return context

    def _durable_ingest_transactions(self) -> list[dict[str, Any]]:
        rows = []
        for transaction_id in self._durable.transaction_ids():
            tx = self._durable.get_transaction(transaction_id)
            if tx is not None and self._durable_ingest_context(tx) is not None:
                rows.append(tx)
        return rows

    def _durable_ingest_payload(self, tx: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
        context = self._durable_ingest_context(tx)
        payload = (context or {}).get("consumer_payload")
        if not isinstance(payload, dict) or not isinstance(payload.get("document"), dict):
            raise RuntimeError("DURABLE_INGEST_CONSUMER_PAYLOAD_INVALID")
        case = self._load_case(payload.get("case_id"))
        self._require_writable_case(case)
        expected = payload["document"]
        matches = [x for x in case.get("documents", []) if isinstance(x, dict) and
                   (x.get("document_id") == expected.get("document_id") or x.get("ingest_id") == expected.get("ingest_id"))]
        if len(matches) > 1:
            raise RuntimeError("DURABLE_INGEST_DOCUMENT_DUPLICATE")
        return payload, case, matches

    def _verify_committed_ingest_mutation(self, transaction_id: str, *, expected_ingest_id: str | None = None,
                                          expected_decision_sha: str | None = None, expected_snapshot_id: str | None = None,
                                          expected_snapshot_sha: str | None = None, expected_case_id: str | None = None,
                                          expected_document_id: str | None = None) -> None:
        if expected_ingest_id is not None and transaction_id != self._durable_ingest_tx_id(expected_ingest_id):
            raise RuntimeError("DURABLE_INGEST_TRANSACTION_BINDING_MISMATCH")
        self._durable.verify_committed(transaction_id)
        tx = self._durable.get_transaction(transaction_id)
        request = tx.get("request") if isinstance(tx, dict) else None
        context = self._durable_ingest_context(tx) if isinstance(tx, dict) else None
        if expected_ingest_id is not None:
            if not isinstance(request, dict) or request.get("ingest_id") != expected_ingest_id:
                raise RuntimeError("DURABLE_INGEST_TRANSACTION_BINDING_MISMATCH")
            expected_pairs = (("decision_sha256", expected_decision_sha), ("snapshot_id", expected_snapshot_id),
                              ("snapshot_sha256", expected_snapshot_sha))
            if any(value is not None and request.get(key) != value for key, value in expected_pairs):
                raise RuntimeError("DURABLE_INGEST_TRANSACTION_BINDING_MISMATCH")
            if not isinstance(context, dict) or context.get("application") != "CASE_INGEST_DOCUMENT":
                raise RuntimeError("DURABLE_INGEST_TRANSACTION_BINDING_MISMATCH")
            if expected_case_id is not None and context.get("case_id") != expected_case_id:
                raise RuntimeError("DURABLE_INGEST_TRANSACTION_BINDING_MISMATCH")
            if expected_document_id is not None and context.get("document_id") != expected_document_id:
                raise RuntimeError("DURABLE_INGEST_TRANSACTION_BINDING_MISMATCH")
        payload, _, matches = self._durable_ingest_payload(tx)
        if len(matches) != 1 or canonical_sha256(matches[0]) != canonical_sha256(payload["document"]):
            raise RuntimeError("DURABLE_INGEST_DOCUMENT_RECORD_MISMATCH")

    def _recover_ingest_durable_mutations(self) -> None:
        with self._write_lock():
            self._durable.recover()
            for tx in self._durable_ingest_transactions():
                if tx["state"] == "COMMITTED":
                    self._verify_committed_ingest_mutation(tx["transaction_id"])
                    continue
                payload, case, matches = self._durable_ingest_payload(tx)
                expected = payload["document"]
                if matches and canonical_sha256(matches[0]) != canonical_sha256(expected):
                    raise RuntimeError("DURABLE_INGEST_DOCUMENT_RECORD_MISMATCH")
                if not matches:
                    case.setdefault("documents", []).append(json.loads(json.dumps(expected, ensure_ascii=False)))
                    self._save_case(case)
                self._durable.commit(tx["transaction_id"])

    def _snapshot_store(self):
        return json.loads(self.snapshot_index_path.read_text(encoding="utf-8"))

    def _observation_store(self):
        return json.loads(self.observations_path.read_text(encoding="utf-8"))

    def _retrieval_store(self):
        return json.loads(self.retrievals_path.read_text(encoding="utf-8"))

    def _ingest_store(self):
        return json.loads(self.ingest_receipts_path.read_text(encoding="utf-8"))

    def _active_inbox_files(self) -> list[Path]:
        out = []
        for fp in self.inbox_root.rglob("*"):
            if not fp.is_file():
                continue
            try:
                rel = fp.relative_to(self.inbox_root)
            except ValueError:
                continue
            if rel.parts and rel.parts[0].casefold() in {"processed", "unresolved"}:
                continue
            if rel.as_posix().casefold() == "_inbox-rules.md":
                continue
            out.append(fp)
        return sorted(out, key=lambda x: str(x).casefold())

    def _resolve_inbox_path(self, relative_path: str):
        root = self.inbox_root.resolve()
        raw = Path(os.path.abspath(str(self.inbox_root / relative_path)))
        try:
            rel = raw.relative_to(root)
        except ValueError as exc:
            raise ValueError("INBOX_PATH_ESCAPE") from exc
        if rel.parts and rel.parts[0].casefold() in {"processed", "unresolved"}:
            raise ValueError("INBOX_PATH_NOT_ACTIVE")
        current = root
        for part in rel.parts:
            current = current / part
            if is_reparse_point(current):
                raise ValueError("INBOX_PATH_REPARSE_POINT")
        try:
            fp = raw.resolve(strict=True)
            fp.relative_to(root)
        except (OSError, ValueError) as exc:
            raise ValueError("INBOX_PATH_ESCAPE") from exc
        if not fp.is_file():
            raise ValueError("INBOX_SOURCE_NOT_REGULAR_FILE")
        return fp

    def _snapshot_record(self, snapshot_id: str):
        rows=[x for x in self._snapshot_store().get("snapshots",[]) if x.get("snapshot_id")==snapshot_id]
        if len(rows)!=1: raise ValueError("SNAPSHOT_NOT_FOUND")
        return rows[0]

    def _latest_observation(self, snapshot_id: str):
        rows=[x for x in self._observation_store().get("observations",[]) if x.get("snapshot_id")==snapshot_id]
        return rows[-1] if rows else None

    def _resolved_regular_file(self, raw_path: Path, allowed_root: Path) -> Path | None:
        try:
            raw = raw_path.expanduser()
            root = allowed_root.resolve(strict=True)
            raw_abs = Path(os.path.abspath(str(raw)))
            if is_reparse_point(raw_abs):
                return None
            try:
                lexical_rel = raw_abs.relative_to(root)
            except ValueError:
                lexical_rel = None
            if lexical_rel is not None:
                current = root
                for part in lexical_rel.parts:
                    current = current / part
                    if is_reparse_point(current):
                        return None
            resolved = raw_abs.resolve(strict=True)
            rel = resolved.relative_to(root)
            current = root
            for part in rel.parts:
                current = current / part
                if is_reparse_point(current):
                    return None
            if not resolved.is_file():
                return None
            return resolved
        except (OSError, RuntimeError, ValueError):
            return None

    def _snapshot_candidates(self, rec: dict[str, Any], sha: str, source_relative: str) -> list[Path]:
        candidates: list[Path] = []
        relative = rec.get("snapshot_relative_path")
        if isinstance(relative, str) and relative:
            candidates.append(self.snapshots_root / Path(relative))
        raw = rec.get("snapshot_path")
        if isinstance(raw, str) and raw:
            candidates.append(Path(raw))
        candidates.append(self.snapshots_root / sha[:2] / (sha + "__" + safe_filename(Path(source_relative).name)))
        return candidates

    def _snapshot_file_status(self, rec: dict[str, Any]) -> tuple[Path | None, str]:
        sha = str(rec.get("snapshot_sha256") or "").casefold()
        source_sha = str(rec.get("source_sha256") or "").casefold()
        source_relative = str(rec.get("source_relative_path") or "")
        if not re.fullmatch(r"[0-9a-f]{64}", sha) or source_sha != sha or not source_relative:
            return None, "INVALID_METADATA"
        unauthenticated_regular_file = False
        for candidate in self._snapshot_candidates(rec, sha, source_relative):
            resolved = self._resolved_regular_file(candidate, self.snapshots_root)
            if resolved is None:
                continue
            unauthenticated_regular_file = True
            if rec.get("size_bytes") is not None and resolved.stat().st_size != int(rec["size_bytes"]):
                continue
            if sha256_file(resolved).casefold() != sha:
                continue
            return resolved, "OK"
        return None, "HASH_MISMATCH" if unauthenticated_regular_file else "MISSING"

    def _snapshot_file(self, rec: dict[str, Any]) -> Path | None:
        return self._snapshot_file_status(rec)[0]

    def _stable_capture(self, src: Path):
        last_error="INBOX_SNAPSHOT_UNSTABLE_SOURCE"
        for attempt in range(1,SNAPSHOT_CAPTURE_ATTEMPTS+1):
            pre=src.stat(); tmp=self.snapshots_root/("capture-"+uuid.uuid4().hex+".tmp")
            h=hashlib.sha256(); size=0
            try:
                with src.open("rb") as fin, tmp.open("xb") as fout:
                    while True:
                        chunk=fin.read(1024*1024)
                        if not chunk: break
                        size += len(chunk)
                        if size > MAX_DOCUMENT_BYTES: raise ValueError("DOCUMENT_TOO_LARGE")
                        h.update(chunk); fout.write(chunk)
                    fout.flush(); os.fsync(fout.fileno())
                captured=h.hexdigest(); post=src.stat(); current=sha256_file(src)
                if captured==current and size==post.st_size and pre.st_size==post.st_size:
                    target_dir=self.snapshots_root/captured[:2]; target_dir.mkdir(parents=True,exist_ok=True)
                    target=target_dir/(captured+"__"+safe_filename(src.name))
                    if target.exists():
                        if sha256_file(target)!=captured: raise RuntimeError("SNAPSHOT_EXISTING_HASH_MISMATCH")
                        tmp.unlink(missing_ok=True)
                    else:
                        os.replace(tmp,target)
                    return target,captured,size,attempt
                last_error="INBOX_SNAPSHOT_UNSTABLE_SOURCE"
            finally:
                tmp.unlink(missing_ok=True)
            time.sleep(0.02)
        raise RuntimeError(last_error)

    @archive_write_locked
    def capture_inbox_file(self, relative_path: str):
        src=self._resolve_inbox_path(relative_path)
        current=sha256_file(src); store=self._snapshot_store()
        for row in reversed(store.get("snapshots",[])):
            if row.get("source_relative_path")==relative_path.replace("\\","/") and row.get("source_sha256")==current:
                fp=self._snapshot_file(row)
                if fp is not None and sha256_file(fp)==row.get("snapshot_sha256")==current:
                    resolved=str(fp.resolve())
                    relative=str(fp.resolve().relative_to(self.snapshots_root.resolve())).replace("\\","/")
                    if row.get("snapshot_path")!=resolved or row.get("snapshot_relative_path")!=relative:
                        row["snapshot_path"]=resolved; row["snapshot_relative_path"]=relative
                        store["updated_at"]=now_iso(); atomic_json(self.snapshot_index_path,store)
                    return {**row,"reused":True}
        target,digest,size,attempts=self._stable_capture(src)
        relative=str(target.resolve().relative_to(self.snapshots_root.resolve())).replace("\\","/")
        row={"snapshot_id":"SNAP-"+uuid.uuid4().hex[:12].upper(),"source_relative_path":relative_path.replace("\\","/"),"source_sha256":digest,"snapshot_sha256":digest,"size_bytes":size,"snapshot_path":str(target.resolve()),"snapshot_relative_path":relative,"captured_at":now_iso(),"capture_attempts":attempts}
        store.setdefault("snapshots",[]).append(row); store["updated_at"]=now_iso(); atomic_json(self.snapshot_index_path,store)
        return {**row,"reused":False}

    @archive_write_locked
    def observe_snapshot(self, snapshot_id: str):
        rec=self._snapshot_record(snapshot_id); fp,state=self._snapshot_file_status(rec)
        if fp is None:
            if state == "HASH_MISMATCH": raise RuntimeError("SNAPSHOT_HASH_MISMATCH")
            raise ValueError("SNAPSHOT_FILE_MISSING")
        size=fp.stat().st_size; ext=Path(rec["source_relative_path"]).suffix.casefold()
        observed_text=None; text_sha=None; line_count=None
        if ext in TEXT_OBSERVABLE_EXTENSIONS and size <= MAX_DIRECT_TEXT_BYTES:
            raw=fp.read_bytes(); digest=hashlib.sha256(raw).hexdigest()
            if digest!=rec["snapshot_sha256"]: raise RuntimeError("SNAPSHOT_HASH_MISMATCH")
            for enc in ("utf-8-sig","utf-16","utf-16-le","utf-16-be"):
                try: observed_text=raw.decode(enc); break
                except UnicodeDecodeError: continue
            if observed_text is None: status=OBSERVATION_UNREADABLE
            else:
                status=OBSERVATION_COMPLETE; text_sha=hashlib.sha256(observed_text.encode("utf-8")).hexdigest(); line_count=len(observed_text.splitlines())
        else:
            digest=sha256_file(fp)
            if digest!=rec["snapshot_sha256"]: raise RuntimeError("SNAPSHOT_HASH_MISMATCH")
            status=OBSERVATION_BINARY
        existing=self._latest_observation(snapshot_id)
        if existing and existing.get("snapshot_sha256")==rec["snapshot_sha256"] and existing.get("observation_status")==status:
            result=dict(existing); result["reused"]=True
        else:
            result={"observation_id":"OBS-"+uuid.uuid4().hex[:12].upper(),"snapshot_id":snapshot_id,"snapshot_sha256":rec["snapshot_sha256"],"observation_status":status,"text_sha256":text_sha,"char_count":len(observed_text) if observed_text is not None else None,"line_count":line_count,"observed_at":now_iso()}
            store=self._observation_store(); store.setdefault("observations",[]).append(result); store["updated_at"]=now_iso(); atomic_json(self.observations_path,store); result["reused"]=False
        if observed_text is not None: result["observed_text"]=observed_text
        return result

    @archive_write_locked
    def retrieve_snapshot_text(self, snapshot_id: str, plan_hash: str):
        if not isinstance(plan_hash,str) or not re.fullmatch(r"[0-9a-f]{64}",plan_hash): raise ValueError("TEXT_RETRIEVAL_PLAN_HASH_INVALID")
        rec=self._snapshot_record(snapshot_id); obs=self._latest_observation(snapshot_id)
        if not obs or obs.get("observation_status")!=OBSERVATION_COMPLETE: raise ValueError("SNAPSHOT_TEXT_NOT_COMPLETE")
        fp,state=self._snapshot_file_status(rec)
        if fp is None:
            if state == "HASH_MISMATCH": raise RuntimeError("SNAPSHOT_HASH_MISMATCH")
            raise ValueError("SNAPSHOT_FILE_MISSING")
        raw=fp.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=rec["snapshot_sha256"]: raise RuntimeError("SNAPSHOT_HASH_MISMATCH")
        text=None
        for enc in ("utf-8-sig","utf-16","utf-16-le","utf-16-be"):
            try: text=raw.decode(enc); break
            except UnicodeDecodeError: continue
        text_sha=hashlib.sha256(text.encode("utf-8")).hexdigest() if text is not None else None
        if text is None or text_sha!=obs.get("text_sha256"): raise RuntimeError("SNAPSHOT_TEXT_HASH_MISMATCH")
        retrieval_id="RET-"+uuid.uuid4().hex[:12].upper()
        units=text_review_units(text); review_units=[]; manifest=[]
        for u in units:
            material=f"{plan_hash}|{retrieval_id}|{u['unit_id']}|{u['start']}|{u['end']}|{u['sha256']}"
            key=hashlib.sha256(material.encode("utf-8")).hexdigest()
            meta={"unit_id":u["unit_id"],"start":u["start"],"end":u["end"],"sha256":u["sha256"],"assessment_key":key}
            manifest.append(meta); review_units.append({**u,"assessment_key":key})
        manifest_sha=hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()
        retrieval={"retrieval_id":retrieval_id,"plan_hash":plan_hash,"snapshot_id":snapshot_id,"snapshot_sha256":rec["snapshot_sha256"],"observation_id":obs["observation_id"],"text_sha256":text_sha,"char_count":len(text),"unit_count":len(units),"unit_manifest_sha256":manifest_sha,"unit_manifest":manifest,"retrieved_at":now_iso()}
        store=self._retrieval_store(); store.setdefault("retrievals",[]).append(retrieval); store["updated_at"]=now_iso(); atomic_json(self.retrievals_path,store)
        return {**retrieval,"observed_text":text,"review_units":review_units}

    def verify_text_retrieval(self, retrieval_id: str, expected_plan_hash: str | None = None):
        rows=[x for x in self._retrieval_store().get("retrievals",[]) if x.get("retrieval_id")==retrieval_id]
        if len(rows)!=1: return {"ok":False,"error":"TEXT_RETRIEVAL_NOT_FOUND"}
        r=rows[0]
        if expected_plan_hash is not None and r.get("plan_hash")!=expected_plan_hash: return {"ok":False,"error":"TEXT_RETRIEVAL_PLAN_HASH_MISMATCH"}
        try: rec=self._snapshot_record(r.get("snapshot_id",""))
        except Exception: return {"ok":False,"error":"TEXT_RETRIEVAL_SNAPSHOT_MISSING"}
        obs=self._latest_observation(r.get("snapshot_id","")); fp,state=self._snapshot_file_status(rec)
        if fp is None:
            error = "TEXT_RETRIEVAL_SNAPSHOT_HASH_MISMATCH" if state == "HASH_MISMATCH" else "TEXT_RETRIEVAL_SNAPSHOT_MISSING"
            return {"ok":False,"error":error}
        raw=fp.read_bytes(); digest=hashlib.sha256(raw).hexdigest()
        if digest!=r.get("snapshot_sha256") or digest!=rec.get("snapshot_sha256"): return {"ok":False,"error":"TEXT_RETRIEVAL_SNAPSHOT_HASH_MISMATCH"}
        if not obs or obs.get("observation_id")!=r.get("observation_id") or obs.get("observation_status")!=OBSERVATION_COMPLETE: return {"ok":False,"error":"TEXT_RETRIEVAL_OBSERVATION_MISMATCH"}
        text=None
        for enc in ("utf-8-sig","utf-16","utf-16-le","utf-16-be"):
            try: text=raw.decode(enc); break
            except UnicodeDecodeError: continue
        if text is None or hashlib.sha256(text.encode("utf-8")).hexdigest()!=r.get("text_sha256"): return {"ok":False,"error":"TEXT_RETRIEVAL_TEXT_HASH_MISMATCH"}
        units=text_review_units(text); manifest=[]
        for u in units:
            material=f"{r.get('plan_hash')}|{r.get('retrieval_id')}|{u['unit_id']}|{u['start']}|{u['end']}|{u['sha256']}"
            key=hashlib.sha256(material.encode("utf-8")).hexdigest()
            manifest.append({"unit_id":u["unit_id"],"start":u["start"],"end":u["end"],"sha256":u["sha256"],"assessment_key":key})
        manifest_sha=hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()
        if manifest_sha!=r.get("unit_manifest_sha256") or manifest!=r.get("unit_manifest"): return {"ok":False,"error":"TEXT_RETRIEVAL_UNIT_MANIFEST_MISMATCH"}
        required={u["assessment_key"]:u for u in manifest}
        return {"ok":True,"retrieval":r,"required_assessments":required}

    def prepare_inbox(self):
        last=None
        for _ in range(SNAPSHOT_CAPTURE_ATTEMPTS):
            for fp in self._active_inbox_files():
                rp=str(fp.relative_to(self.inbox_root)).replace("\\","/")
                snap=self.capture_inbox_file(rp); self.observe_snapshot(snap["snapshot_id"])
            inv=self.inventory(); last=inv
            if all(x.get("snapshot_current") is True for x in inv.get("inbox_files",[])): return inv
            time.sleep(0.02)
        raise RuntimeError("INBOX_PREPARE_UNSTABLE")

    def inventory(self) -> dict[str, Any]:
        cases=[]
        for d in self._case_directories():
            rec={"case_id":d.name}
            for name,key in (("CASE.json","case_json"),("CASE.md","case_md")):
                fp=d/name; rec[key]={"exists":fp.is_file(),"sha256":sha256_file(fp) if fp.is_file() else None}
            docs=[]; seen=set(); doc_dir=d/"documents"
            candidates=[]
            if doc_dir.exists():
                candidates.extend(x for x in doc_dir.rglob("*") if x.is_file())
            case_fp=d/"CASE.json"
            if case_fp.is_file():
                try:
                    case_data=json.loads(case_fp.read_text(encoding="utf-8"))
                except Exception:
                    case_data={}
                workspace=case_data.get("workspace_folder")
                if isinstance(workspace,str) and workspace:
                    workspace_root=d/workspace
                    if workspace_root.is_dir() and not is_reparse_point(workspace_root):
                        candidates.extend(x for x in workspace_root.rglob("DOC-*__*") if x.is_file())
            for fp in sorted(candidates,key=lambda x:str(x).casefold()):
                resolved=str(fp.resolve())
                if resolved in seen:
                    continue
                seen.add(resolved)
                docs.append({"relative_path":str(fp.relative_to(d)).replace("\\","/"),"sha256":sha256_file(fp),"size_bytes":fp.stat().st_size})
            rec["documents"]=docs; cases.append(rec)

        snaps=self._snapshot_store().get("snapshots",[]); observations=self._observation_store().get("observations",[]); inbox=[]
        for fp in self._active_inbox_files():
            rp=str(fp.relative_to(self.inbox_root)).replace("\\","/"); source_sha=sha256_file(fp)
            matches=[x for x in snaps if x.get("source_relative_path")==rp and x.get("source_sha256")==source_sha]
            snap=matches[-1] if matches else None; obs=None; snapshot_current=False
            if snap:
                sp=self._snapshot_file(snap); snapshot_current=sp is not None and sha256_file(sp)==snap.get("snapshot_sha256")==source_sha
                if snapshot_current:
                    obsrows=[x for x in observations if x.get("snapshot_id")==snap.get("snapshot_id") and x.get("snapshot_sha256")==source_sha]
                    obs=obsrows[-1] if obsrows else None
            inbox.append({"relative_path":rp,"sha256":source_sha,"size_bytes":fp.stat().st_size,"extension":fp.suffix.casefold(),"snapshot_current":snapshot_current,"snapshot_id":snap.get("snapshot_id") if snap else None,"snapshot_sha256":snap.get("snapshot_sha256") if snap else None,"observation_id":obs.get("observation_id") if obs else None,"observation_status":obs.get("observation_status") if obs else None,"text_sha256":obs.get("text_sha256") if obs else None})
        snapshot={"schema_version":4,"case_archives":cases,"inbox_files":inbox,"control_files":[],"matter_topology":self._matter_store.inventory()}
        snapshot["inventory_sha256"]=hashlib.sha256(json.dumps(snapshot,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()
        return snapshot

    def _archive_number_for_year(self, year: int) -> str:
        highest = 0
        prefix = f"IRL-{year:04d}-"
        for d in self._case_directories():
            fp = d / "CASE.json"
            if not fp.is_file():
                continue
            try:
                value = json.loads(fp.read_text(encoding="utf-8")).get("archive_number")
            except Exception:
                continue
            if isinstance(value, str) and value.startswith(prefix) and value[len(prefix):].isdigit():
                highest = max(highest, int(value[len(prefix):]))
        return f"{prefix}{highest + 1:06d}"

    def _workspace_name(self, archive_number: str, display_name: str) -> str:
        return archive_number + " - " + safe_filename(display_name)

    def _ensure_case_workspace(self, case: dict[str, Any]) -> Path:
        folder = case.get("workspace_folder")
        if not isinstance(folder, str) or not folder:
            raise RuntimeError("CASE_WORKSPACE_FOLDER_MISSING")
        case_dir = self._case_dir(case["case_id"])
        raw_root = case_dir / folder
        if raw_root.exists() and is_reparse_point(raw_root):
            raise RuntimeError("CASE_WORKSPACE_REPARSE_POINT")
        raw_root.mkdir(parents=True, exist_ok=True)
        root = raw_root.resolve()
        try:
            root.relative_to(case_dir)
        except ValueError as exc:
            raise RuntimeError("CASE_WORKSPACE_ESCAPE") from exc
        if root.parent != case_dir:
            raise RuntimeError("CASE_WORKSPACE_NOT_DIRECT_CHILD")
        paths = list(set(DOCUMENT_CATEGORIES.values())) + [("01-Client-Statements",), ("07-Timeline",), ("08-Analysis",)]
        for parts in paths:
            current = root
            for part in parts:
                current = current / part
                if current.exists() and is_reparse_point(current):
                    raise RuntimeError("CASE_WORKSPACE_CATEGORY_REPARSE_POINT")
                current.mkdir(exist_ok=True)
        return root

    def _case_dir(self, case_id: str) -> Path:
        if not is_case_id(case_id or ""):
            raise ValueError("CASE_ID_INVALID")
        raw = self.root / case_id
        if raw.exists() and is_reparse_point(raw):
            raise ValueError("CASE_PATH_REPARSE_POINT")
        path = raw.resolve()
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise ValueError("CASE_PATH_ESCAPE") from exc
        if raw.exists() and path.parent != self.root:
            raise ValueError("CASE_PATH_NOT_DIRECT_CHILD")
        return path

    def _case_json_path(self, case_id: str) -> Path:
        return self._case_dir(case_id) / "CASE.json"

    def _load_case(self, case_id: str) -> dict[str, Any]:
        path = self._case_json_path(case_id)
        if not path.is_file():
            raise FileNotFoundError("CASE_NOT_FOUND")
        return json.loads(path.read_text(encoding="utf-8"))

    def _load_index(self) -> dict[str, Any]:
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _case_directories(self) -> list[Path]:
        rows = []
        for item in self.root.iterdir():
            if not is_case_id(item.name):
                continue
            if is_reparse_point(item):
                raise RuntimeError(f"CASE_DIRECTORY_REPARSE_POINT:{item.name}")
            if not item.is_dir():
                continue
            resolved = item.resolve()
            if resolved.parent != self.root:
                raise RuntimeError(f"CASE_DIRECTORY_ESCAPE:{item.name}")
            rows.append(item)
        return sorted(rows, key=lambda x: x.name)

    def _is_legacy_case(self, case: dict[str, Any]) -> bool:
        return is_legacy_case_id(str(case.get("case_id", "")))

    def _require_writable_case(self, case: dict[str, Any]) -> None:
        if self._is_legacy_case(case):
            raise RuntimeError("LEGACY_CASE_READ_ONLY_REQUIRES_MIGRATION")

    def _search_blob(self, case: dict[str, Any]) -> str:
        values = [case.get("case_id", ""), case.get("display_name", ""), case.get("summary", ""), case.get("subject", ""), case.get("stage", ""), case.get("case_number", ""), case.get("source_status", ""), case.get("matter_id", ""), case.get("matter_archive_number", ""), case.get("proceeding_id", ""), case.get("proceeding_archive_number", "")]
        values.extend(case.get("aliases", []) if isinstance(case.get("aliases"), list) else [])
        values.extend(case.get("primary_persons", []) if isinstance(case.get("primary_persons"), list) else [])
        values.extend(case.get("cross_case_ids", []) if isinstance(case.get("cross_case_ids"), list) else [])
        values.extend(case.get("open_questions", []) if isinstance(case.get("open_questions"), list) else [])
        for p in case.get("parties", []):
            if isinstance(p, dict):
                values.extend([p.get("name", ""), p.get("role", "")])
                values.extend(p.get("aliases", []) if isinstance(p.get("aliases"), list) else [])
        for d in case.get("documents", []):
            if isinstance(d, dict):
                values.extend(d.get(k, "") for k in ("title", "original_filename", "description", "external_reference", "filename", "document_type", "authority", "relationship", "date"))
                values.extend(d.get("tags", []) if isinstance(d.get("tags"), list) else [])
        return normalize_fa(" ".join(str(x) for x in values if x))

    def _index_record(self, case: dict[str, Any]) -> dict[str, Any]:
        legacy = self._is_legacy_case(case)
        aliases = list(case.get("aliases", [])) if isinstance(case.get("aliases"), list) else []
        if case.get("case_number"): aliases.append(str(case["case_number"]))
        party_names = [p.get("name") for p in case.get("parties", []) if isinstance(p, dict) and p.get("name")]
        party_names.extend(str(x) for x in case.get("primary_persons", []) if x)
        return {
            "case_id": case["case_id"],
            "display_name": case.get("display_name") or case.get("subject") or case["case_id"],
            "aliases": sorted(set(aliases)),
            "party_names": sorted(set(party_names)),
            "status": case.get("status") or case.get("stage"),
            "archive_number": case.get("archive_number"),
            "workspace_folder": case.get("workspace_folder"),
            "matter_id": case.get("matter_id"), "matter_archive_number": case.get("matter_archive_number"),
            "proceeding_id": case.get("proceeding_id"), "proceeding_archive_number": case.get("proceeding_archive_number"),
            "updated_at": case.get("updated_at"),
            "schema_kind": "legacy-v0" if legacy else "v1",
            "read_only": legacy,
            "search_blob": self._search_blob(case),
        }

    @archive_write_locked
    def rebuild_index(self) -> dict[str, Any]:
        rows = []
        for d in self._case_directories():
            fp = d / "CASE.json"
            if not fp.is_file():
                continue
            case = json.loads(fp.read_text(encoding="utf-8"))
            if case.get("case_id") != d.name:
                raise ValueError(f"CASE_ID_DIRECTORY_MISMATCH:{d.name}")
            rows.append(self._index_record(case))
        rows.sort(key=lambda x: (x.get("display_name", ""), x.get("case_id", "")))
        current = self._load_index()
        if current.get("cases") != rows:
            current = {"schema_version": 1, "updated_at": now_iso(), "cases": rows}
            atomic_json(self.index_path, current)
        return {"case_count": len(rows), "legacy_count": sum(1 for x in rows if x.get("read_only")), "index_path": str(self.index_path)}

    def _update_index(self, case: dict[str, Any]) -> None:
        index = self._load_index()
        rows = [x for x in index.get("cases", []) if x.get("case_id") != case["case_id"]]
        rows.append(self._index_record(case))
        rows.sort(key=lambda x: (x.get("display_name", ""), x.get("case_id", "")))
        index = {"schema_version": 1, "updated_at": now_iso(), "cases": rows}
        atomic_json(self.index_path, index)

    def _save_case(self, case: dict[str, Any]) -> None:
        self._require_writable_case(case)
        case["updated_at"] = now_iso()
        path = self._case_json_path(case["case_id"])
        atomic_json(path, case)
        atomic_text(path.with_name("CASE.md"), self.render_markdown(case))
        if case.get("archive_number") and case.get("workspace_folder"):
            atomic_json(path.with_name("CASE-INDEX.json"), {
                "schema_version": 1,
                "case_id": case["case_id"],
                "archive_number": case["archive_number"],
                "display_name": case.get("display_name"),
                "workspace_folder": case["workspace_folder"],
                "updated_at": case["updated_at"],
            })
        self._update_index(case)

    def _create_case_unlocked(self, display_name: str, aliases: list[str] | None = None, parties: list[dict[str, Any]] | None = None, summary: str = "", status: str = "OPEN", created_from_ingest_id: str | None = None, case_id_override: str | None = None) -> dict[str, Any]:
        if not isinstance(display_name, str) or not display_name.strip():
            raise ValueError("CASE_DISPLAY_NAME_REQUIRED")
        index = self._load_index()
        if len(index.get("cases", [])) >= MAX_CASES:
            raise RuntimeError("CASE_ARCHIVE_LIMIT_REACHED")
        case_id = case_id_override or ("CASE-" + datetime.now().strftime("%Y%m%d") + "-" + uuid.uuid4().hex[:8].upper())
        if not CASE_ID_RE.fullmatch(case_id):
            raise ValueError("CASE_ID_OVERRIDE_INVALID")
        archive_number = self._archive_number_for_year(datetime.now().year)
        workspace_folder = self._workspace_name(archive_number, display_name.strip())
        case_dir = self._case_dir(case_id)
        case_dir.mkdir(parents=False, exist_ok=False)
        (case_dir / "documents").mkdir()
        case = {
            "schema_version": 1, "case_id": case_id, "archive_number": archive_number,
            "workspace_folder": workspace_folder, "display_name": display_name.strip(),
            "aliases": sorted({x.strip() for x in (aliases or []) if isinstance(x, str) and x.strip()}),
            "status": status, "summary": summary.strip() if isinstance(summary, str) else "",
            "parties": parties or [], "created_at": now_iso(), "updated_at": now_iso(),
            "created_from_ingest_id": created_from_ingest_id,
            "statements": [], "events": [], "notes": [], "decisions": [], "claims": [], "defenses": [],
            "open_questions": [], "contradictions": [], "currentness": [], "documents": [],
        }
        self._ensure_case_workspace(case)
        self._save_case(case)
        return {"case_id": case_id, "archive_number": archive_number, "workspace_folder": workspace_folder, "case_dir": str(case_dir), "case_md": str(case_dir / "CASE.md")}

    @archive_write_locked
    def create(self, display_name: str, aliases: list[str] | None = None, parties: list[dict[str, Any]] | None = None, summary: str = "", status: str = "OPEN") -> dict[str, Any]:
        return self._create_case_unlocked(display_name, aliases, parties, summary, status)

    def search(self, query: str, limit: int = 50) -> list[dict[str, Any]]:
        needle = normalize_fa(query)
        if not needle:
            raise ValueError("SEARCH_QUERY_REQUIRED")
        ranked = []
        for row in self._load_index().get("cases", []):
            exact_case = normalize_fa(row.get("case_id", "")) == needle
            exact_alias = any(normalize_fa(str(x)) == needle for x in row.get("aliases", []))
            exact_name = normalize_fa(row.get("display_name", "")) == needle or any(normalize_fa(str(x)) == needle for x in row.get("party_names", []))
            if exact_case or exact_alias or exact_name or needle in row.get("search_blob", ""):
                rank = 0 if exact_case else 1 if exact_alias else 2 if exact_name else 3
                ranked.append((rank, row.get("display_name", ""), row.get("case_id", ""), row))
        ranked.sort(key=lambda x: (x[0], x[1], x[2]))
        results = [{k: v for k, v in row.items() if k != "search_blob"} for _, _, _, row in ranked]
        return results[: max(1, min(int(limit), 100))]

    def get(self, case_id: str) -> dict[str, Any]:
        case = self._load_case(case_id)
        md_path = self._case_json_path(case_id).with_name("CASE.md")
        if not md_path.is_file():
            raise FileNotFoundError("CASE_MD_NOT_FOUND")
        legacy = self._is_legacy_case(case)
        return {"case": case, "case_md_path": str(md_path), "case_md": md_path.read_text(encoding="utf-8"), "schema_kind": "legacy-v0" if legacy else "v1", "read_only": legacy}

    @archive_write_locked
    def append(self, case_id: str, entry_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        if entry_type not in ENTRY_TYPES or not isinstance(payload, dict):
            raise ValueError("ARCHIVE_ENTRY_INVALID")
        case = self._load_case(case_id)
        self._require_writable_case(case)
        mapping = {"statement": "statements", "event": "events", "note": "notes", "decision": "decisions", "claim": "claims", "defense": "defenses", "open_question": "open_questions", "contradiction": "contradictions", "currentness": "currentness"}
        field = mapping[entry_type]
        entry = dict(payload)
        entry.setdefault("entry_id", entry_type.upper() + "-" + uuid.uuid4().hex[:10].upper())
        entry.setdefault("recorded_at", now_iso())
        case[field].append(entry)
        self._save_case(case)
        return {"case_id": case_id, "entry_type": entry_type, "entry_id": entry["entry_id"], "case_md": str(self._case_dir(case_id) / "CASE.md")}

    @archive_write_locked
    def add_document(self, case_id: str, source_path: str, title: str | None = None, description: str = "", tags: list[str] | None = None) -> dict[str, Any]:
        case = self._load_case(case_id)
        self._require_writable_case(case)
        if len(case.get("documents", [])) >= MAX_DOCUMENTS_PER_CASE:
            raise RuntimeError("CASE_DOCUMENT_LIMIT_REACHED")
        src = Path(source_path)
        if not src.is_absolute():
            raise ValueError("DOCUMENT_SOURCE_MUST_BE_ABSOLUTE")
        if src.is_symlink() or not src.is_file():
            raise ValueError("DOCUMENT_SOURCE_NOT_REGULAR_FILE")
        src = src.resolve()
        if src.suffix.casefold() not in SAFE_EXTENSIONS:
            raise ValueError("DOCUMENT_EXTENSION_NOT_ALLOWED")
        size = src.stat().st_size
        if size > MAX_DOCUMENT_BYTES:
            raise ValueError("DOCUMENT_TOO_LARGE")
        digest = sha256_file(src)
        for item in case.get("documents", []):
            if item.get("sha256") == digest and item.get("storage_status") == "LOCAL_IMMUTABLE_COPY":
                return {"case_id": case_id, "document_id": item["document_id"], "deduplicated": True, "sha256": digest, "path": item.get("local_path")}
        doc_id = "DOC-" + uuid.uuid4().hex[:12].upper()
        filename = safe_filename(src.name)
        target = self._case_dir(case_id) / "documents" / f"{doc_id}__{filename}"
        tmp = target.with_name(target.name + ".tmp-" + uuid.uuid4().hex)
        with src.open("rb") as fin, tmp.open("xb") as fout:
            shutil.copyfileobj(fin, fout, length=1024 * 1024)
            fout.flush(); os.fsync(fout.fileno())
        if sha256_file(tmp) != digest:
            tmp.unlink(missing_ok=True)
            raise RuntimeError("DOCUMENT_COPY_HASH_MISMATCH")
        os.replace(tmp, target)
        item = {
            "document_id": doc_id, "title": (title or src.name).strip(), "original_filename": src.name,
            "description": description, "tags": tags or [], "storage_status": "LOCAL_IMMUTABLE_COPY",
            "sha256": digest, "size_bytes": size, "local_path": str(target), "added_at": now_iso(),
        }
        case["documents"].append(item)
        self._save_case(case)
        return {"case_id": case_id, "document_id": doc_id, "deduplicated": False, "sha256": digest, "path": str(target)}

    @archive_write_locked
    def register_document(self, case_id: str, title: str, external_reference: str, sha256: str | None = None, notes: str = "") -> dict[str, Any]:
        case = self._load_case(case_id)
        self._require_writable_case(case)
        if len(case.get("documents", [])) >= MAX_DOCUMENTS_PER_CASE:
            raise RuntimeError("CASE_DOCUMENT_LIMIT_REACHED")
        if not title.strip() or not external_reference.strip():
            raise ValueError("DOCUMENT_REFERENCE_FIELDS_REQUIRED")
        if sha256 is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", sha256):
            raise ValueError("DOCUMENT_REFERENCE_SHA_INVALID")
        doc_id = "DOC-" + uuid.uuid4().hex[:12].upper()
        item = {"document_id": doc_id, "title": title.strip(), "storage_status": "CHAT_ONLY_REFERENCE", "external_reference": external_reference.strip(), "sha256": sha256.lower() if sha256 else None, "notes": notes, "added_at": now_iso()}
        case["documents"].append(item)
        self._save_case(case)
        return {"case_id": case_id, "document_id": doc_id, "storage_status": "CHAT_ONLY_REFERENCE"}

    def _ingest_id(self, decision: dict[str, Any]) -> str:
        payload = json.dumps(decision, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return "ING-" + hashlib.sha256(payload).hexdigest()[:16].upper()

    def _find_case_created_from_ingest(self, ingest_id: str) -> dict[str, Any] | None:
        for d in self._case_directories():
            fp = d / "CASE.json"
            if not fp.is_file():
                continue
            case = json.loads(fp.read_text(encoding="utf-8"))
            if case.get("created_from_ingest_id") == ingest_id:
                return case
        return None

    def _queue_target(self, relative_path: str, queue_root: Path, ingest_id: str) -> Path:
        inbox = self.inbox_root.resolve()
        if is_reparse_point(queue_root):
            raise RuntimeError("INGEST_QUEUE_REPARSE_POINT")
        qroot = queue_root.resolve()
        try:
            qroot.relative_to(inbox)
        except ValueError as exc:
            raise RuntimeError("INGEST_QUEUE_ESCAPE") from exc
        target_dir = qroot / ingest_id
        if is_reparse_point(target_dir):
            raise RuntimeError("INGEST_QUEUE_TARGET_REPARSE_POINT")
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / safe_filename(Path(relative_path).name)
        if is_reparse_point(target):
            raise RuntimeError("INGEST_QUEUE_TARGET_REPARSE_POINT")
        return target

    def _move_raw_to_queue(self, relative_path: str, queue_root: Path, ingest_id: str, expected_sha: str) -> Path:
        target = self._queue_target(relative_path, queue_root, ingest_id)
        raw_candidate = self.inbox_root / relative_path
        if target.exists():
            if not target.is_file():
                raise RuntimeError("INGEST_QUEUE_TARGET_NOT_REGULAR_FILE")
            if sha256_file(target) != expected_sha:
                raise RuntimeError("INGEST_QUEUE_EXISTING_HASH_MISMATCH")
            if raw_candidate.exists() or is_reparse_point(raw_candidate):
                raise RuntimeError("INGEST_QUEUE_TARGET_COLLISION")
            return target
        src = self._resolve_inbox_path(relative_path)
        if sha256_file(src) != expected_sha:
            raise RuntimeError("INGEST_RAW_SOURCE_HASH_MISMATCH")
        os.replace(src, target)
        if is_reparse_point(target) or not target.is_file():
            raise RuntimeError("INGEST_QUEUE_MOVE_TARGET_INVALID")
        if sha256_file(target) != expected_sha:
            raise RuntimeError("INGEST_QUEUE_MOVE_HASH_MISMATCH")
        return target

    def _persist_ingest_receipt(self, store: dict[str, Any], receipt: dict[str, Any]) -> None:
        rows = [x for x in store.get("receipts", []) if x.get("ingest_id") != receipt["ingest_id"]]
        rows.append(receipt)
        store["receipts"] = rows
        store["updated_at"] = now_iso()
        atomic_json(self.ingest_receipts_path, store)

    def _categorized_copy_unlocked(self, case: dict[str, Any], snapshot_path: Path, decision: dict[str, Any],
                                   ingest_id: str, decision_sha: str, added_at: str) -> tuple[dict[str, Any], str]:
        workspace = self._ensure_case_workspace(case)
        parts = DOCUMENT_CATEGORIES[decision["document_category"]]
        doc_id = self._ingest_document_id(case["case_id"], ingest_id)
        filename = doc_id + "__" + safe_filename(Path(decision["source_relative_path"]).name)
        relative = Path(*parts, filename).as_posix()
        target = workspace / Path(relative)
        item = {
            "document_id": doc_id, "ingest_id": ingest_id, "title": decision["document_title"].strip(),
            "original_filename": Path(decision["source_relative_path"]).name,
            "document_category": decision["document_category"], "storage_status": "LOCAL_IMMUTABLE_COPY",
            "storage_layout": "CATEGORIZED_CASE_WORKSPACE_V1", "sha256": decision["snapshot_sha256"],
            "size_bytes": snapshot_path.stat().st_size, "local_path": str(target),
            "source_snapshot_id": decision["snapshot_id"], "source_relative_path": decision["source_relative_path"],
            "description": decision.get("document_description", ""), "added_at": added_at,
        }
        tx_id = self._durable_ingest_tx_id(ingest_id)
        request = {"application": "CASE_INGEST_DOCUMENT", "ingest_id": ingest_id,
                   "decision_sha256": decision_sha, "snapshot_id": decision["snapshot_id"],
                   "snapshot_sha256": decision["snapshot_sha256"]}
        destination_relative = target.relative_to(self.root).as_posix()
        context = {
            "application": "CASE_INGEST_DOCUMENT", "case_id": case["case_id"],
            "document_id": doc_id, "destination_relative_path": destination_relative,
            "snapshot_sha256": decision["snapshot_sha256"],
            "consumer_payload": {"case_id": case["case_id"], "ingest_id": ingest_id, "document": item},
        }
        self._durable.plan_file(
            tx_id, request, context, source_path=snapshot_path,
            expected_sha256=decision["snapshot_sha256"], expected_size=item["size_bytes"],
            destination_path=target,
        )
        self._durable.materialize(tx_id, request=request, resolved_context=context)
        matches = [x for x in case.get("documents", []) if isinstance(x, dict) and
                   (x.get("ingest_id") == ingest_id or x.get("document_id") == doc_id)]
        if len(matches) > 1:
            raise RuntimeError("DURABLE_INGEST_DOCUMENT_DUPLICATE")
        if matches and canonical_sha256(matches[0]) != canonical_sha256(item):
            raise RuntimeError("DURABLE_INGEST_DOCUMENT_RECORD_MISMATCH")
        if not matches:
            case.setdefault("documents", []).append(item)
        return item, tx_id

    @archive_write_locked
    def commit_ingest(self, decision: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(decision, dict):
            raise ValueError("INGEST_DECISION_INVALID:INGEST_DECISION_OBJECT_REQUIRED")
        ingest_id = self._ingest_id(decision)
        decision_sha = hashlib.sha256(json.dumps(decision, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        store = self._ingest_store()
        existing = [x for x in store.get("receipts", []) if x.get("ingest_id") == ingest_id]
        if len(existing) > 1:
            raise RuntimeError("INGEST_RECEIPT_DUPLICATE_ID")
        pending = existing[0] if existing else None
        if pending and pending.get("decision_sha256") != decision_sha:
            raise RuntimeError("INGEST_RECEIPT_ID_COLLISION")
        if pending and pending.get("state") == "COMMITTED":
            if pending.get("disposition") in {"NEW_CASE", "EXISTING_CASE"}:
                expected_tx = self._durable_ingest_tx_id(ingest_id)
                durable_tx = pending.get("durable_transaction_id")
                legacy_allowed = self._durability_policy.is_legacy_allowed(ingest_id)
                has_durable_marker = bool(durable_tx) or pending.get("durable_ingest_version") is not None
                if not legacy_allowed or has_durable_marker:
                    if pending.get("durable_ingest_version") != DURABLE_INGEST_RECEIPT_VERSION:
                        raise RuntimeError("DURABLE_INGEST_RECEIPT_DOWNGRADE_DETECTED")
                    if durable_tx != expected_tx or not pending.get("case_id") or not pending.get("document_id"):
                        raise RuntimeError("DURABLE_INGEST_TRANSACTION_BINDING_MISMATCH")
                    self._verify_committed_ingest_mutation(
                        durable_tx,
                        expected_ingest_id=ingest_id,
                        expected_decision_sha=decision_sha,
                        expected_snapshot_id=decision.get("snapshot_id"),
                        expected_snapshot_sha=decision.get("snapshot_sha256"),
                        expected_case_id=pending.get("case_id"),
                        expected_document_id=pending.get("document_id"),
                    )
                if pending.get("matter_id"):
                    case = self._load_case(pending["case_id"])
                    topology_tx = self._matter_store.finalize_binding_unlocked(ingest_id, case)
                    for key in ("matter_id", "matter_archive_number", "proceeding_id", "proceeding_archive_number"):
                        if pending.get(key) != topology_tx.get(key):
                            raise RuntimeError("INGEST_COMMITTED_TOPOLOGY_RECEIPT_MISMATCH")
            return {**pending, "deduplicated": True}

        errors = validate_ingest_decision(decision)
        if errors:
            raise ValueError("INGEST_DECISION_INVALID:" + "|".join(errors))
        if pending and pending.get("state") != "PENDING":
            raise RuntimeError("INGEST_RECEIPT_STATE_INVALID")

        rec = self._snapshot_record(decision["snapshot_id"])
        if rec.get("snapshot_sha256") != decision["snapshot_sha256"] or rec.get("source_relative_path") != decision["source_relative_path"]:
            raise RuntimeError("INGEST_SNAPSHOT_BINDING_MISMATCH")
        snapshot_path, state = self._snapshot_file_status(rec)
        if snapshot_path is None:
            raise RuntimeError("INGEST_SNAPSHOT_NOT_AUTHENTIC:" + state)
        disposition = decision["disposition"]
        queue = self.unresolved_root if disposition == "UNRESOLVED" else self.processed_root
        case = None
        case_needs_create = False
        planned_document_id = None
        if disposition in {"EXISTING_CASE", "NEW_CASE"}:
            if disposition == "EXISTING_CASE":
                case = self._load_case(decision["case_id"])
                self._require_writable_case(case)
            else:
                case = self._find_case_created_from_ingest(ingest_id)
                if case is None:
                    case_id = self._ingest_case_id(ingest_id, rec)
                    case = {"case_id": case_id, "matter_id": None, "proceeding_id": None, "documents": []}
                    case_needs_create = True
            planned_document_id = self._ingest_document_id(case["case_id"], ingest_id)
            preview_case = json.loads(json.dumps(case, ensure_ascii=False))
            self._matter_store.bind_case_unlocked(
                preview_case, decision["topology"], binding_id=ingest_id,
                current_document_id=planned_document_id,
                current_document_sha=decision["snapshot_sha256"],
                dry_run=True,
            )

        if pending is None:
            source = self._resolve_inbox_path(decision["source_relative_path"])
            if sha256_file(source) != decision["snapshot_sha256"]:
                raise RuntimeError("INGEST_RAW_SOURCE_HASH_MISMATCH")
            pending = {
                "ingest_id": ingest_id, "decision_sha256": decision_sha, "protocol": INGEST_PROTOCOL,
                "state": "PENDING", "disposition": disposition, "reason": decision["reason"],
                "source_relative_path": decision["source_relative_path"], "snapshot_id": decision["snapshot_id"],
                "snapshot_sha256": decision["snapshot_sha256"], "pending_at": now_iso(),
            }
            if disposition in {"NEW_CASE", "EXISTING_CASE"}:
                pending["durable_ingest_version"] = DURABLE_INGEST_RECEIPT_VERSION
            self._persist_ingest_receipt(store, pending)
        else:
            raw_candidate = self.inbox_root / decision["source_relative_path"]
            if raw_candidate.exists() or is_reparse_point(raw_candidate):
                source = self._resolve_inbox_path(decision["source_relative_path"])
                if sha256_file(source) != decision["snapshot_sha256"]:
                    raise RuntimeError("INGEST_RAW_SOURCE_HASH_MISMATCH")
            else:
                queued = self._queue_target(decision["source_relative_path"], queue, ingest_id)
                if not queued.is_file() or is_reparse_point(queued) or sha256_file(queued) != decision["snapshot_sha256"]:
                    raise RuntimeError("INGEST_PENDING_SOURCE_AND_QUEUE_MISSING")

        if disposition in {"UNRESOLVED", "NOT_RELEVANT"}:
            moved = self._move_raw_to_queue(decision["source_relative_path"], queue, ingest_id, decision["snapshot_sha256"])
            receipt = {**pending, "state": "COMMITTED", "case_id": None, "archive_number": None,
                "document_id": None, "queue_path": str(moved), "committed_at": now_iso()}
            self._persist_ingest_receipt(store, receipt)
            return {**receipt, "deduplicated": False}
        if case is None or planned_document_id is None:
            raise RuntimeError("INGEST_ACTIVE_CASE_PREFLIGHT_MISSING")
        if case_needs_create:
            nc = decision["new_case"]
            made = self._create_case_unlocked(
                nc["display_name"], nc.get("aliases"), nc.get("parties"),
                nc.get("summary", ""), nc.get("status", "OPEN"), ingest_id,
                case_id_override=case["case_id"],
            )
            case = self._load_case(made["case_id"])

        document, durable_tx = self._categorized_copy_unlocked(
            case, snapshot_path, decision, ingest_id, decision_sha, pending["pending_at"])
        if document["document_id"] != planned_document_id:
            raise RuntimeError("INGEST_DOCUMENT_ID_PLAN_MISMATCH")
        existing_statement_ids = {x.get("ingest_statement_key") for x in case.get("statements", []) if isinstance(x, dict)}
        for idx, statement in enumerate(decision.get("statements", [])):
            key = ingest_id + f":{idx}"
            if key in existing_statement_ids:
                continue
            case.setdefault("statements", []).append({
                "entry_id": "STATEMENT-" + uuid.uuid4().hex[:10].upper(),
                "ingest_statement_key": key, "ingest_id": ingest_id,
                "statement_type": statement["statement_type"],
                "verification_status": STATEMENT_VERIFICATION,
                "speaker_name": statement.get("speaker_name"), "party_id": statement.get("party_id"),
                "role": statement.get("role", ""), "text": statement["text"].strip(),
                "source_anchor": statement["source_anchor"], "recorded_at": now_iso(),
            })
        if not any(isinstance(x, dict) and x.get("ingest_id") == ingest_id for x in case.get("events", [])):
            case.setdefault("events", []).append({
                "entry_id": "EVENT-" + uuid.uuid4().hex[:10].upper(), "ingest_id": ingest_id,
                "summary": "Intake document categorized and archived from authenticated snapshot.",
                "recorded_at": now_iso(),
            })

        topology_result = self._matter_store.bind_case_unlocked(
            case, decision["topology"], binding_id=ingest_id,
            current_document_id=document["document_id"], current_document_sha=document["sha256"],
        )
        self._save_case(case)
        self._matter_store.finalize_binding_unlocked(topology_result["binding_id"], case)
        self._durable.commit(durable_tx)
        moved = self._move_raw_to_queue(
            decision["source_relative_path"], self.processed_root, ingest_id, decision["snapshot_sha256"])
        receipt = {**pending, "state": "COMMITTED", "case_id": case["case_id"],
            "archive_number": case.get("archive_number"), "workspace_folder": case.get("workspace_folder"),
            "matter_id": topology_result["matter_id"], "matter_archive_number": topology_result["matter_archive_number"],
            "proceeding_id": topology_result["proceeding_id"], "proceeding_archive_number": topology_result["proceeding_archive_number"],
            "document_id": document["document_id"], "document_category": decision["document_category"],
            "durable_ingest_version": DURABLE_INGEST_RECEIPT_VERSION,
            "durable_transaction_id": durable_tx, "queue_path": str(moved),
            "statement_count": len(decision.get("statements", [])), "committed_at": now_iso(),
        }
        self._persist_ingest_receipt(store, receipt)
        return {**receipt, "deduplicated": False}

    @archive_write_locked
    def topology_bind_case(self, case_id: str, binding: dict[str, Any], current_document_id: str | None = None):
        case = self._load_case(case_id)
        result = self._matter_store.bind_case_unlocked(case, binding, current_document_id=current_document_id)
        if not self._is_legacy_case(case):
            self._save_case(case)
        self._matter_store.finalize_binding_unlocked(result["binding_id"], case)
        return result

    def matter_search(self, query: str): return self._matter_store.search(query)
    def matter_get(self, matter_id: str): return self._matter_store.get(matter_id)
    def matter_verify(self, matter_id: str): return self._matter_store.verify(matter_id)
    def entity_search(self, query: str): return self._matter_store.entity_search(query)

    def verify(self, case_id: str) -> dict[str, Any]:
        case = self._load_case(case_id)
        legacy = self._is_legacy_case(case)
        errors = []
        warnings = []
        case_doc_root = (self._case_dir(case_id) / "documents").resolve()
        for item in case.get("documents", []):
            if not isinstance(item, dict):
                errors.append("DOCUMENT_RECORD_INVALID")
                continue
            storage = item.get("storage_status") or item.get("storage_class")
            if storage != "LOCAL_IMMUTABLE_COPY":
                continue
            label = item.get("document_id") or item.get("filename") or "UNKNOWN"
            raw_path = item.get("local_path") or item.get("archive_path")
            if not raw_path:
                errors.append(f"DOCUMENT_PATH_MISSING:{label}")
                continue
            allowed_root = case_doc_root
            if item.get("storage_layout") == "CATEGORIZED_CASE_WORKSPACE_V1":
                workspace_folder = case.get("workspace_folder")
                if not isinstance(workspace_folder, str) or not workspace_folder:
                    errors.append(f"DOCUMENT_WORKSPACE_MISSING:{label}")
                    continue
                raw_workspace = self._case_dir(case_id) / workspace_folder
                if is_reparse_point(raw_workspace) or not raw_workspace.is_dir():
                    errors.append(f"DOCUMENT_WORKSPACE_INVALID:{label}")
                    continue
                allowed_root = raw_workspace.resolve()
                try:
                    allowed_root.relative_to(self._case_dir(case_id))
                except ValueError:
                    errors.append(f"DOCUMENT_WORKSPACE_INVALID:{label}")
                    continue
            p = self._resolved_regular_file(Path(raw_path), allowed_root)
            if p is None:
                errors.append(f"DOCUMENT_PATH_INVALID:{label}")
                continue
            expected_sha = str(item.get("sha256") or "").casefold()
            if not expected_sha or sha256_file(p).casefold() != expected_sha:
                errors.append(f"DOCUMENT_HASH_MISMATCH:{label}")
            if item.get("size_bytes") is not None and p.stat().st_size != int(item["size_bytes"]):
                errors.append(f"DOCUMENT_SIZE_MISMATCH:{label}")
            if legacy and item.get("source_path"):
                source = self._resolved_regular_file(Path(item["source_path"]), self.inbox_root)
                if source is None:
                    errors.append(f"LEGACY_SOURCE_PATH_INVALID:{label}")
                elif expected_sha and sha256_file(source).casefold() != expected_sha:
                    errors.append(f"LEGACY_SOURCE_HASH_MISMATCH:{label}")
        md_path = self._case_json_path(case_id).with_name("CASE.md")
        if legacy:
            if not md_path.is_file():
                errors.append("CASE_MD_MISSING")
            manifest_path = self._case_dir(case_id) / "DOCUMENT-MANIFEST.json"
            if manifest_path.is_file():
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if manifest != case.get("documents", []):
                    errors.append("LEGACY_DOCUMENT_MANIFEST_MISMATCH")
            else:
                warnings.append("LEGACY_DOCUMENT_MANIFEST_MISSING")
            for linked in case.get("cross_case_ids", []):
                if not is_case_id(str(linked)):
                    errors.append(f"CROSS_CASE_ID_INVALID:{linked}")
                elif not self._case_json_path(str(linked)).is_file():
                    errors.append(f"CROSS_CASE_MISSING:{linked}")
        else:
            expected = self.render_markdown(case)
            if not md_path.is_file() or md_path.read_text(encoding="utf-8") != expected:
                errors.append("CASE_MD_STALE_OR_MISSING")
        return {"ok": not errors, "errors": errors, "warnings": warnings, "case_id": case_id, "document_count": len(case.get("documents", [])), "case_md": str(md_path), "schema_kind": "legacy-v0" if legacy else "v1", "read_only": legacy}

    def render_markdown(self, case: dict[str, Any]) -> str:
        out = [f"# پرونده: {case.get('display_name','')}", "", f"- شماره بایگانی: `{case.get('archive_number') or 'ثبت نشده'}`", f"- شناسه ماشینی: `{case.get('case_id','')}`", f"- وضعیت: {case.get('status','')}", f"- آخرین بروزرسانی: {case.get('updated_at','')}", "- منبع ساختاریافته حقیقت: `CASE.json` (این فایل مشتق‌شده است).", ""]
        out += ["## خلاصه", "", case.get("summary") or "ثبت نشده.", "", "## طرفین و نقش‌ها", ""]
        if case.get("parties"):
            for p in case["parties"]:
                aliases = ", ".join(p.get("aliases", [])) if isinstance(p, dict) else ""
                out.append(f"- **{p.get('name','نامشخص')}** — {p.get('role','نقش نامشخص')}" + (f" — نام‌های دیگر: {aliases}" if aliases else ""))
        else: out.append("- ثبت نشده.")
        out += ["", "## اظهارات اشخاص", ""]
        if case.get("statements"):
            for s in case["statements"]:
                who = s.get("speaker_name") or s.get("party_id") or s.get("witness_id") or "نامشخص"
                role = s.get("role", "")
                text = s.get("text") or s.get("summary") or ""
                stype = s.get("statement_type") or "STATEMENT"
                verification = s.get("verification_status") or "UNSPECIFIED"
                out += [f"### {who}" + (f" — {role}" if role else ""), "", text, "", f"- نوع: `{stype}`", f"- وضعیت اثبات: `{verification}`", f"- ثبت: `{s.get('entry_id','')}` | تاریخ/مرجع: {s.get('date') or s.get('source_anchor') or 'نامشخص'}", ""]
        else: out.append("اظهاری ثبت نشده.\n")
        sections = [("رویدادها و خط زمانی", "events"), ("ادعاها/خواسته‌ها", "claims"), ("دفاع‌ها", "defenses"), ("تصمیم‌ها و آراء", "decisions"), ("تناقض‌ها و نکات تعارض", "contradictions"), ("وضعیت تازگی قانون/منبع", "currentness"), ("سؤالات باز", "open_questions"), ("یادداشت‌ها", "notes")]
        for title, field in sections:
            out += [f"## {title}", ""]
            items = case.get(field, [])
            if not items: out.append("- ثبت نشده.\n"); continue
            for item in items:
                text = item.get("text") or item.get("summary") or item.get("description") or json.dumps(item, ensure_ascii=False)
                out.append(f"- {text}  ")
                if item.get("entry_id"): out.append(f"  شناسه: `{item['entry_id']}`")
            out.append("")
        out += ["## اسناد و مدارک", ""]
        if case.get("documents"):
            for d in case["documents"]:
                out.append(f"- `{d.get('document_id')}` — **{d.get('title','')}** — `{d.get('storage_status')}` — SHA-256: `{d.get('sha256') or 'ثبت نشده'}`")
                if d.get("local_path"): out.append(f"  - مسیر محلی: `{d['local_path']}`")
                if d.get("external_reference"): out.append(f"  - مرجع خارجی/چت: `{d['external_reference']}`")
        else: out.append("- سندی ثبت نشده.")
        out += ["", "---", "این خلاصه برای جلوگیری از توضیح دوباره پرونده تولید می‌شود؛ برای استناد دقیق همیشه CASE.json و اصل اسناد/هش‌ها بررسی شوند.", ""]
        return "\n".join(out)
