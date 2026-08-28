from __future__ import annotations

import hashlib
import time
import json
import os
import re
import shutil
import unicodedata
import uuid
import io
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from functools import wraps

CASE_ID_RE = re.compile(r"^CASE-[0-9]{8}-[A-F0-9]{8}$")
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

    def _snapshot_store(self):
        return json.loads(self.snapshot_index_path.read_text(encoding="utf-8"))

    def _observation_store(self):
        return json.loads(self.observations_path.read_text(encoding="utf-8"))

    def _retrieval_store(self):
        return json.loads(self.retrievals_path.read_text(encoding="utf-8"))

    def _resolve_inbox_path(self, relative_path: str):
        fp=(self.inbox_root / relative_path).resolve()
        try:
            fp.relative_to(self.inbox_root.resolve())
        except ValueError as exc:
            raise ValueError("INBOX_PATH_ESCAPE") from exc
        if fp.is_symlink() or not fp.is_file():
            raise ValueError("INBOX_SOURCE_NOT_REGULAR_FILE")
        return fp

    def _snapshot_record(self, snapshot_id: str):
        rows=[x for x in self._snapshot_store().get("snapshots",[]) if x.get("snapshot_id")==snapshot_id]
        if len(rows)!=1: raise ValueError("SNAPSHOT_NOT_FOUND")
        return rows[0]

    def _latest_observation(self, snapshot_id: str):
        rows=[x for x in self._observation_store().get("observations",[]) if x.get("snapshot_id")==snapshot_id]
        return rows[-1] if rows else None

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
                fp=Path(row.get("snapshot_path",""))
                if fp.is_file() and sha256_file(fp)==row.get("snapshot_sha256")==current:
                    return {**row,"reused":True}
        target,digest,size,attempts=self._stable_capture(src)
        row={"snapshot_id":"SNAP-"+uuid.uuid4().hex[:12].upper(),"source_relative_path":relative_path.replace("\\","/"),"source_sha256":digest,"snapshot_sha256":digest,"size_bytes":size,"snapshot_path":str(target.resolve()),"captured_at":now_iso(),"capture_attempts":attempts}
        store.setdefault("snapshots",[]).append(row); store["updated_at"]=now_iso(); atomic_json(self.snapshot_index_path,store)
        return {**row,"reused":False}

    @archive_write_locked
    def observe_snapshot(self, snapshot_id: str):
        rec=self._snapshot_record(snapshot_id); fp=Path(rec["snapshot_path"])
        try: fp.resolve().relative_to(self.snapshots_root.resolve())
        except ValueError as exc: raise ValueError("SNAPSHOT_PATH_ESCAPE") from exc
        if fp.is_symlink() or not fp.is_file(): raise ValueError("SNAPSHOT_FILE_MISSING")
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
        fp=Path(rec["snapshot_path"]); raw=fp.read_bytes()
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
        obs=self._latest_observation(r.get("snapshot_id","")); fp=Path(rec.get("snapshot_path",""))
        if not fp.is_file(): return {"ok":False,"error":"TEXT_RETRIEVAL_SNAPSHOT_MISSING"}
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
            for fp in sorted((x for x in self.inbox_root.rglob("*") if x.is_file()), key=lambda x:str(x).casefold()):
                rp=str(fp.relative_to(self.inbox_root)).replace("\\","/")
                snap=self.capture_inbox_file(rp); self.observe_snapshot(snap["snapshot_id"])
            inv=self.inventory(); last=inv
            if all(x.get("snapshot_current") is True for x in inv.get("inbox_files",[])): return inv
            time.sleep(0.02)
        raise RuntimeError("INBOX_PREPARE_UNSTABLE")

    def inventory(self) -> dict[str, Any]:
        cases=[]
        for d in sorted((x for x in self.root.iterdir() if x.is_dir() and CASE_ID_RE.fullmatch(x.name)),key=lambda x:x.name):
            rec={"case_id":d.name}
            for name,key in (("CASE.json","case_json"),("CASE.md","case_md")):
                fp=d/name; rec[key]={"exists":fp.is_file(),"sha256":sha256_file(fp) if fp.is_file() else None}
            docs=[]; doc_dir=d/"documents"
            if doc_dir.exists():
                for fp in sorted((x for x in doc_dir.rglob("*") if x.is_file()),key=lambda x:str(x).casefold()): docs.append({"relative_path":str(fp.relative_to(d)).replace("\\","/"),"sha256":sha256_file(fp),"size_bytes":fp.stat().st_size})
            rec["documents"]=docs; cases.append(rec)

        snaps=self._snapshot_store().get("snapshots",[]); observations=self._observation_store().get("observations",[]); inbox=[]
        for fp in sorted((x for x in self.inbox_root.rglob("*") if x.is_file()),key=lambda x:str(x).casefold()):
            rp=str(fp.relative_to(self.inbox_root)).replace("\\","/"); source_sha=sha256_file(fp)
            matches=[x for x in snaps if x.get("source_relative_path")==rp and x.get("source_sha256")==source_sha]
            snap=matches[-1] if matches else None; obs=None; snapshot_current=False
            if snap:
                sp=Path(snap.get("snapshot_path","")); snapshot_current=sp.is_file() and sha256_file(sp)==snap.get("snapshot_sha256")==source_sha
                if snapshot_current:
                    obsrows=[x for x in observations if x.get("snapshot_id")==snap.get("snapshot_id") and x.get("snapshot_sha256")==source_sha]
                    obs=obsrows[-1] if obsrows else None
            inbox.append({"relative_path":rp,"sha256":source_sha,"size_bytes":fp.stat().st_size,"extension":fp.suffix.casefold(),"snapshot_current":snapshot_current,"snapshot_id":snap.get("snapshot_id") if snap else None,"snapshot_sha256":snap.get("snapshot_sha256") if snap else None,"observation_id":obs.get("observation_id") if obs else None,"observation_status":obs.get("observation_status") if obs else None,"text_sha256":obs.get("text_sha256") if obs else None})
        snapshot={"schema_version":3,"case_archives":cases,"inbox_files":inbox,"control_files":[]}
        snapshot["inventory_sha256"]=hashlib.sha256(json.dumps(snapshot,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()
        return snapshot

    def _case_dir(self, case_id: str) -> Path:
        if not CASE_ID_RE.fullmatch(case_id or ""):
            raise ValueError("CASE_ID_INVALID")
        path = (self.root / case_id).resolve()
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise ValueError("CASE_PATH_ESCAPE") from exc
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

    def _search_blob(self, case: dict[str, Any]) -> str:
        values = [case.get("case_id", ""), case.get("display_name", ""), case.get("summary", "")]
        values.extend(case.get("aliases", []))
        for p in case.get("parties", []):
            if isinstance(p, dict):
                values.extend([p.get("name", ""), p.get("role", "")])
                values.extend(p.get("aliases", []) if isinstance(p.get("aliases"), list) else [])
        return normalize_fa(" ".join(str(x) for x in values if x))

    def _index_record(self, case: dict[str, Any]) -> dict[str, Any]:
        return {
            "case_id": case["case_id"],
            "display_name": case["display_name"],
            "aliases": case.get("aliases", []),
            "party_names": [p.get("name") for p in case.get("parties", []) if isinstance(p, dict) and p.get("name")],
            "status": case.get("status"),
            "updated_at": case.get("updated_at"),
            "search_blob": self._search_blob(case),
        }

    def _update_index(self, case: dict[str, Any]) -> None:
        index = self._load_index()
        rows = [x for x in index.get("cases", []) if x.get("case_id") != case["case_id"]]
        rows.append(self._index_record(case))
        rows.sort(key=lambda x: (x.get("display_name", ""), x.get("case_id", "")))
        index = {"schema_version": 1, "updated_at": now_iso(), "cases": rows}
        atomic_json(self.index_path, index)

    def _save_case(self, case: dict[str, Any]) -> None:
        case["updated_at"] = now_iso()
        path = self._case_json_path(case["case_id"])
        atomic_json(path, case)
        atomic_text(path.with_name("CASE.md"), self.render_markdown(case))
        self._update_index(case)

    @archive_write_locked
    def create(self, display_name: str, aliases: list[str] | None = None, parties: list[dict[str, Any]] | None = None, summary: str = "", status: str = "OPEN") -> dict[str, Any]:
        if not isinstance(display_name, str) or not display_name.strip():
            raise ValueError("CASE_DISPLAY_NAME_REQUIRED")
        index = self._load_index()
        if len(index.get("cases", [])) >= MAX_CASES:
            raise RuntimeError("CASE_ARCHIVE_LIMIT_REACHED")
        case_id = "CASE-" + datetime.now().strftime("%Y%m%d") + "-" + uuid.uuid4().hex[:8].upper()
        case_dir = self._case_dir(case_id)
        case_dir.mkdir(parents=False, exist_ok=False)
        (case_dir / "documents").mkdir()
        case = {
            "schema_version": 1,
            "case_id": case_id,
            "display_name": display_name.strip(),
            "aliases": sorted({x.strip() for x in (aliases or []) if isinstance(x, str) and x.strip()}),
            "status": status,
            "summary": summary.strip() if isinstance(summary, str) else "",
            "parties": parties or [],
            "created_at": now_iso(),
            "updated_at": now_iso(),
            "statements": [], "events": [], "notes": [], "decisions": [], "claims": [], "defenses": [],
            "open_questions": [], "contradictions": [], "currentness": [], "documents": [],
        }
        self._save_case(case)
        return {"case_id": case_id, "case_dir": str(case_dir), "case_md": str(case_dir / "CASE.md")}

    def search(self, query: str, limit: int = 50) -> list[dict[str, Any]]:
        needle = normalize_fa(query)
        if not needle:
            raise ValueError("SEARCH_QUERY_REQUIRED")
        results = []
        for row in self._load_index().get("cases", []):
            if needle in row.get("search_blob", "") or normalize_fa(row.get("case_id", "")) == needle:
                results.append({k: v for k, v in row.items() if k != "search_blob"})
        return results[: max(1, min(int(limit), 100))]

    def get(self, case_id: str) -> dict[str, Any]:
        case = self._load_case(case_id)
        md_path = self._case_json_path(case_id).with_name("CASE.md")
        return {"case": case, "case_md_path": str(md_path), "case_md": md_path.read_text(encoding="utf-8")}

    @archive_write_locked
    def append(self, case_id: str, entry_type: str, payload: dict[str, Any]) -> dict[str, Any]:
        if entry_type not in ENTRY_TYPES or not isinstance(payload, dict):
            raise ValueError("ARCHIVE_ENTRY_INVALID")
        case = self._load_case(case_id)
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

    def verify(self, case_id: str) -> dict[str, Any]:
        case = self._load_case(case_id)
        errors = []
        for item in case.get("documents", []):
            if item.get("storage_status") == "LOCAL_IMMUTABLE_COPY":
                p = Path(item.get("local_path", ""))
                try:
                    p.resolve().relative_to(self._case_dir(case_id) / "documents")
                except Exception:
                    errors.append(f"DOCUMENT_PATH_INVALID:{item.get('document_id')}"); continue
                if p.is_symlink() or not p.is_file():
                    errors.append(f"DOCUMENT_MISSING:{item.get('document_id')}")
                elif sha256_file(p) != item.get("sha256"):
                    errors.append(f"DOCUMENT_HASH_MISMATCH:{item.get('document_id')}")
        md_path = self._case_json_path(case_id).with_name("CASE.md")
        expected = self.render_markdown(case)
        if not md_path.is_file() or md_path.read_text(encoding="utf-8") != expected:
            errors.append("CASE_MD_STALE_OR_MISSING")
        return {"ok": not errors, "errors": errors, "case_id": case_id, "document_count": len(case.get("documents", [])), "case_md": str(md_path)}

    def render_markdown(self, case: dict[str, Any]) -> str:
        out = [f"# پرونده: {case.get('display_name','')}", "", f"- شناسه: `{case.get('case_id','')}`", f"- وضعیت: {case.get('status','')}", f"- آخرین بروزرسانی: {case.get('updated_at','')}", "- منبع ساختاریافته حقیقت: `CASE.json` (این فایل مشتق‌شده است).", ""]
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
                out += [f"### {who}" + (f" — {role}" if role else ""), "", text, "", f"- ثبت: `{s.get('entry_id','')}` | تاریخ/مرجع: {s.get('date') or s.get('source_anchor') or 'نامشخص'}", ""]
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
