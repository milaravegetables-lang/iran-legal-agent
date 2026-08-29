from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from matter_topology import PROTOCOL, validate_topology_binding

MATTER_ID_RE = re.compile(r"^MATTER-[0-9]{8}-[A-F0-9]{8}$")
PROCEEDING_ID_RE = re.compile(r"^PR-[0-9]{8}-[A-F0-9]{8}$")
ENTITY_ID_RE = re.compile(r"^ENT-[A-F0-9]{12}$")
NEW_CASE_DAY_RE = re.compile(r"^CASE-([0-9]{8})-[A-F0-9]{8}$")
DAY_RE = re.compile(r"^[0-9]{8}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def atomic_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        f.write(payload); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def is_reparse(path: Path) -> bool:
    try:
        info = os.lstat(path)
    except OSError:
        return False
    attrs = getattr(info, "st_file_attributes", 0)
    return stat.S_ISLNK(info.st_mode) or bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def canonical_sha(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def safe_leaf(path: Path, code: str, required: bool = False) -> Path:
    if is_reparse(path):
        raise RuntimeError(code)
    if required and not path.is_file():
        raise FileNotFoundError(code.replace("REPARSE_POINT", "MISSING"))
    return path


def safe_name(value: str) -> str:
    name = re.sub(r"[<>:\"/\\|?*\x00-\x1f]", "_", value).strip(" .")
    return (name or "matter")[:160]


def norm(value: str) -> str:
    text = unicodedata.normalize("NFKC", value or "").replace("ي", "ی").replace("ك", "ک")
    text = re.sub(r"[^\w\u0600-\u06FF]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip().casefold()


class MatterTopologyStore:
    def __init__(self, archive: Any):
        self.archive = archive
        self.root = archive.root
        self.matters_root = self.root / "MATTERS"
        if is_reparse(self.matters_root):
            raise RuntimeError("MATTERS_ROOT_REPARSE_POINT")
        self.matters_root.mkdir(parents=True, exist_ok=True)
        if is_reparse(self.matters_root):
            raise RuntimeError("MATTERS_ROOT_REPARSE_POINT")
        self.entity_path = self.root / "ENTITY-REGISTRY.json"
        self.index_path = self.root / "MATTER-INDEX.json"
        self.transactions_path = self.root / "MATTER-TRANSACTIONS.json"
        self.legacy_links_path = self.root / "LEGACY-TOPOLOGY-LINKS.json"
        for control in (self.entity_path, self.index_path, self.transactions_path, self.legacy_links_path):
            if is_reparse(control):
                raise RuntimeError("MATTER_CONTROL_REPARSE_POINT")
        if not self.entity_path.exists():
            atomic_json(self.entity_path, {"schema_version": 1, "updated_at": now_iso(), "entities": []})
        if not self.index_path.exists():
            atomic_json(self.index_path, {"schema_version": 1, "updated_at": now_iso(), "matters": []})
        if not self.transactions_path.exists():
            atomic_json(self.transactions_path, {"schema_version": 1, "updated_at": now_iso(), "transactions": []})
        if not self.legacy_links_path.exists():
            atomic_json(self.legacy_links_path, {"schema_version": 1, "updated_at": now_iso(), "links": []})
        self._recover_transactions()

    def _entities(self) -> dict[str, Any]:
        safe_leaf(self.entity_path, "ENTITY_REGISTRY_REPARSE_POINT", required=True)
        return json.loads(self.entity_path.read_text(encoding="utf-8"))

    def _index(self) -> dict[str, Any]:
        safe_leaf(self.index_path, "MATTER_INDEX_REPARSE_POINT", required=True)
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _transactions(self) -> dict[str, Any]:
        safe_leaf(self.transactions_path, "MATTER_TRANSACTIONS_REPARSE_POINT", required=True)
        return json.loads(self.transactions_path.read_text(encoding="utf-8"))

    def _save_transactions(self, store: dict[str, Any]) -> None:
        safe_leaf(self.transactions_path, "MATTER_TRANSACTIONS_REPARSE_POINT")
        store["updated_at"] = now_iso()
        atomic_json(self.transactions_path, store)

    def _legacy_links(self) -> dict[str, Any]:
        safe_leaf(self.legacy_links_path, "LEGACY_TOPOLOGY_LINKS_REPARSE_POINT", required=True)
        return json.loads(self.legacy_links_path.read_text(encoding="utf-8"))

    def _save_legacy_links(self, store: dict[str, Any]) -> None:
        safe_leaf(self.legacy_links_path, "LEGACY_TOPOLOGY_LINKS_REPARSE_POINT")
        store["updated_at"] = now_iso()
        atomic_json(self.legacy_links_path, store)

    def _legacy_link_for_case(self, case_id: str) -> dict[str, Any] | None:
        rows = [x for x in self._legacy_links().get("links", []) if isinstance(x, dict) and x.get("case_id") == case_id]
        if len(rows) > 1:
            raise RuntimeError("LEGACY_TOPOLOGY_LINK_DUPLICATE:" + case_id)
        return rows[0] if rows else None

    def _case_link(self, case: dict[str, Any]) -> tuple[str | None, str | None]:
        if self.archive._is_legacy_case(case):
            link = self._legacy_link_for_case(str(case.get("case_id", "")))
            return ((link or {}).get("matter_id"), (link or {}).get("proceeding_id"))
        return (case.get("matter_id"), case.get("proceeding_id"))

    def legacy_document_id(self, case_id: str, document: dict[str, Any]) -> str:
        digest = str(document.get("sha256") or "").casefold()
        name = str(document.get("filename") or document.get("original_filename") or "")
        return "LEGACY-DOC-" + hashlib.sha256((case_id + "|" + digest + "|" + name).encode("utf-8")).hexdigest()[:12].upper()

    def _matter_dir(self, matter_id: str) -> Path:
        if is_reparse(self.matters_root):
            raise RuntimeError("MATTERS_ROOT_REPARSE_POINT")
        if not MATTER_ID_RE.fullmatch(matter_id or ""):
            raise ValueError("MATTER_ID_INVALID")
        raw = self.matters_root / matter_id
        if is_reparse(raw):
            raise RuntimeError("MATTER_DIRECTORY_REPARSE_POINT")
        resolved = raw.resolve()
        try:
            resolved.relative_to(self.matters_root.resolve())
        except ValueError as exc:
            raise RuntimeError("MATTER_DIRECTORY_ESCAPE") from exc
        if raw.exists() and resolved.parent != self.matters_root.resolve():
            raise RuntimeError("MATTER_DIRECTORY_NOT_DIRECT_CHILD")
        return raw

    def _load_matter(self, matter_id: str) -> dict[str, Any]:
        fp = self._matter_dir(matter_id) / "MATTER.json"
        safe_leaf(fp, "MATTER_JSON_REPARSE_POINT", required=True)
        data = json.loads(fp.read_text(encoding="utf-8"))
        if data.get("matter_id") != matter_id:
            raise RuntimeError("MATTER_ID_MISMATCH")
        return data

    def _binding_id(self, case_id: str, binding: dict[str, Any], binding_id: str | None) -> str:
        if binding_id:
            return binding_id
        raw = json.dumps({"case_id": case_id, "binding": binding}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return "TOP-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16].upper()

    def _identity_day(self, case: dict[str, Any], binding: dict[str, Any]) -> str:
        matter_spec = binding.get("matter", {})
        if matter_spec.get("mode") == "EXISTING":
            matter_id = str(matter_spec.get("matter_id") or "")
            if MATTER_ID_RE.fullmatch(matter_id):
                return matter_id.split("-")[1]
        case_id = str(case.get("case_id") or "")
        m = NEW_CASE_DAY_RE.fullmatch(case_id)
        if m:
            return m.group(1)
        return datetime.now(timezone.utc).strftime("%Y%m%d")

    def _matter_archive_number(self, year: int, tx_store: dict[str, Any] | None = None) -> str:
        prefix = f"IRL-MAT-{year:04d}-"
        high = 0
        for row in self._index().get("matters", []):
            value = row.get("archive_number") if isinstance(row, dict) else None
            if isinstance(value, str) and value.startswith(prefix) and value[len(prefix):].isdigit():
                high = max(high, int(value[len(prefix):]))
        store = tx_store if isinstance(tx_store, dict) else self._transactions()
        for row in store.get("transactions", []):
            value = row.get("matter_archive_number") if isinstance(row, dict) else None
            if isinstance(value, str) and value.startswith(prefix) and value[len(prefix):].isdigit():
                high = max(high, int(value[len(prefix):]))
        return f"{prefix}{high + 1:06d}"

    def _proceeding_archive_number(self, matter_id: str, matter: dict[str, Any], tx_store: dict[str, Any]) -> str:
        high = 0
        for p in matter.get("proceedings", {}).values():
            value = p.get("archive_number") if isinstance(p, dict) else None
            if isinstance(value, str) and re.fullmatch(r"PR-[0-9]{3,}", value):
                high = max(high, int(value.split("-")[1]))
        for row in tx_store.get("transactions", []):
            if not isinstance(row, dict) or row.get("matter_id") != matter_id:
                continue
            value = row.get("proceeding_archive_number")
            if isinstance(value, str) and re.fullmatch(r"PR-[0-9]{3,}", value):
                high = max(high, int(value.split("-")[1]))
        return f"PR-{high + 1:03d}"

    def _transaction_for_binding(self, case: dict[str, Any], binding: dict[str, Any], bid: str, persist: bool) -> dict[str, Any]:
        store = self._transactions()
        other_pending = [x for x in store.get("transactions", []) if isinstance(x, dict) and x.get("state") != "COMMITTED" and x.get("binding_id") != bid]
        if other_pending:
            self._recover_transactions()
            store = self._transactions()
            other_pending = [x for x in store.get("transactions", []) if isinstance(x, dict) and x.get("state") != "COMMITTED" and x.get("binding_id") != bid]
            if other_pending:
                raise RuntimeError("TOPOLOGY_PENDING_TRANSACTION_BLOCKS_MUTATION")
        fingerprint = canonical_sha(binding)
        rows = [x for x in store.get("transactions", []) if isinstance(x, dict) and x.get("binding_id") == bid]
        if len(rows) > 1:
            raise RuntimeError("TOPOLOGY_TRANSACTION_DUPLICATE_ID")
        if rows:
            row = rows[0]
            if row.get("case_id") != case.get("case_id") or row.get("binding_sha256") != fingerprint:
                raise RuntimeError("TOPOLOGY_BINDING_REPLAY_MISMATCH")
            return row
        identity_day = self._identity_day(case, binding)
        if not DAY_RE.fullmatch(identity_day):
            raise RuntimeError("TOPOLOGY_IDENTITY_DAY_INVALID")
        matter_spec = binding["matter"]
        if matter_spec["mode"] == "EXISTING":
            matter = self._load_matter(matter_spec["matter_id"])
            matter_id, matter_archive = matter["matter_id"], matter["archive_number"]
        else:
            matter_id = "MATTER-" + identity_day + "-" + hashlib.sha256((bid + "|matter").encode("utf-8")).hexdigest()[:8].upper()
            matter, matter_archive = {"proceedings": {}}, self._matter_archive_number(int(identity_day[:4]), store)
        proceeding_spec = binding["proceeding"]
        if proceeding_spec["mode"] == "EXISTING":
            proceeding_id = proceeding_spec["proceeding_id"]
            proceeding = matter.get("proceedings", {}).get(proceeding_id)
            if not isinstance(proceeding, dict):
                raise ValueError("TOPOLOGY_PROCEEDING_NOT_IN_MATTER:" + proceeding_id)
            proceeding_archive = proceeding["archive_number"]
        else:
            proceeding_id = "PR-" + identity_day + "-" + hashlib.sha256((bid + "|proceeding").encode("utf-8")).hexdigest()[:8].upper()
            proceeding_archive = self._proceeding_archive_number(matter_id, matter, store)
        row = {
            "binding_id": bid, "binding_sha256": fingerprint, "case_id": case["case_id"],
            "legacy_case": bool(self.archive._is_legacy_case(case)), "identity_day": identity_day,
            "matter_id": matter_id, "matter_archive_number": matter_archive,
            "proceeding_id": proceeding_id, "proceeding_archive_number": proceeding_archive,
            "state": "PENDING", "created_at": now_iso(), "updated_at": now_iso(),
        }
        if persist:
            store.setdefault("transactions", []).append(row)
            self._save_transactions(store)
        return row

    def _store_transaction(self, row: dict[str, Any]) -> None:
        store = self._transactions()
        rows = [x for x in store.get("transactions", []) if isinstance(x, dict) and x.get("binding_id") != row["binding_id"]]
        rows.append(row)
        store["transactions"] = rows
        self._save_transactions(store)

    def _write_legacy_link(self, row: dict[str, Any]) -> None:
        store = self._legacy_links()
        expected = {
            "case_id": row["case_id"], "matter_id": row["matter_id"],
            "matter_archive_number": row["matter_archive_number"],
            "proceeding_id": row["proceeding_id"],
            "proceeding_archive_number": row["proceeding_archive_number"],
            "binding_id": row["binding_id"], "binding_sha256": row["binding_sha256"],
        }
        rows = [x for x in store.get("links", []) if isinstance(x, dict) and x.get("case_id") == row["case_id"]]
        if rows:
            prior = rows[0]
            if any(prior.get(k) != v for k, v in expected.items()):
                raise RuntimeError("LEGACY_TOPOLOGY_LINK_CONFLICT")
            return
        expected["linked_at"] = now_iso()
        store.setdefault("links", []).append(expected)
        self._save_legacy_links(store)

    def _validate_transaction_plan(self, row: dict[str, Any]) -> None:
        plan = {"binding_sha256": row.get("binding_sha256"), "planned_matter": row.get("planned_matter"),
                "planned_entities": row.get("planned_entities"), "planned_case": row.get("planned_case")}
        if row.get("plan_sha256") != canonical_sha(plan):
            raise RuntimeError("TOPOLOGY_TRANSACTION_PLAN_HASH_MISMATCH")

    def _recover_transactions(self) -> None:
        store = self._transactions()
        changed = False
        for original in list(store.get("transactions", [])):
            if not isinstance(original, dict) or original.get("state") == "COMMITTED":
                continue
            row = dict(original)
            if not row.get("planned_matter"):
                continue
            self._validate_transaction_plan(row)
            self._persist_planned_topology(row, mark_state=False)
            case_id = row.get("case_id")
            try:
                case = self.archive._load_case(case_id)
            except FileNotFoundError:
                continue
            if self.archive._is_legacy_case(case):
                self._write_legacy_link(row)
            else:
                planned_case = row.get("planned_case")
                if not isinstance(planned_case, dict) or planned_case.get("case_id") != case_id:
                    raise RuntimeError("TOPOLOGY_RECOVERY_CASE_PLAN_MISSING")
                current_matter, current_proc = self._case_link(case)
                if current_matter not in {None, row["matter_id"]} or current_proc not in {None, row["proceeding_id"]}:
                    raise RuntimeError("TOPOLOGY_RECOVERY_CASE_CONFLICT")
                self.archive._save_case(json.loads(json.dumps(planned_case, ensure_ascii=False)))
            row["state"] = "COMMITTED"
            row["committed_at"] = now_iso()
            row["updated_at"] = now_iso()
            store["transactions"] = [row if x is original else x for x in store.get("transactions", [])]
            changed = True
        if changed:
            self._save_transactions(store)

    def _verify_committed_effect(self, row: dict[str, Any], case: dict[str, Any]) -> None:
        self._validate_transaction_plan(row)
        matter = self._load_matter(row["matter_id"])
        proceeding = matter.get("proceedings", {}).get(row["proceeding_id"])
        if not isinstance(proceeding, dict):
            raise RuntimeError("TOPOLOGY_COMMITTED_PROCEEDING_MISSING")
        if row["case_id"] not in proceeding.get("case_ids", []):
            raise RuntimeError("TOPOLOGY_COMMITTED_CASE_MEMBERSHIP_MISSING")
        linked_matter, linked_proc = self._case_link(case)
        if linked_matter != row["matter_id"] or linked_proc != row["proceeding_id"]:
            raise RuntimeError("TOPOLOGY_COMMITTED_CASE_LINK_MISMATCH")
        if matter.get("created_from_binding_id") == row["binding_id"] and matter.get("binding_sha256") != row["binding_sha256"]:
            raise RuntimeError("TOPOLOGY_COMMITTED_MATTER_FINGERPRINT_MISMATCH")
        if proceeding.get("created_from_binding_id") == row["binding_id"] and proceeding.get("binding_sha256") != row["binding_sha256"]:
            raise RuntimeError("TOPOLOGY_COMMITTED_PROCEEDING_FINGERPRINT_MISMATCH")

    def finalize_binding_unlocked(self, binding_id: str, case: dict[str, Any]) -> dict[str, Any]:
        store = self._transactions()
        rows = [x for x in store.get("transactions", []) if isinstance(x, dict) and x.get("binding_id") == binding_id]
        if len(rows) != 1:
            raise RuntimeError("TOPOLOGY_TRANSACTION_NOT_FOUND")
        row = dict(rows[0])
        if row.get("state") == "COMMITTED":
            return row
        if self.archive._is_legacy_case(case):
            self._write_legacy_link(row)
        else:
            matter_id, proceeding_id = self._case_link(case)
            if matter_id != row["matter_id"] or proceeding_id != row["proceeding_id"]:
                raise RuntimeError("TOPOLOGY_CASE_FINALIZE_MISMATCH")
        row["state"] = "COMMITTED"
        row["committed_at"] = now_iso()
        row["updated_at"] = now_iso()
        self._store_transaction(row)
        return row

    def _resolve_entities(self, participants: list[dict[str, Any]], binding_id: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        store = self._entities()
        registry = {x.get("entity_id"): x for x in store.get("entities", []) if isinstance(x, dict)}
        resolved: list[dict[str, Any]] = []
        changed = False
        for idx, participant in enumerate(participants):
            ref = participant["entity"]
            if ref["mode"] == "EXISTING":
                entity_id = ref["entity_id"]
                if entity_id not in registry:
                    raise ValueError("TOPOLOGY_UNKNOWN_ENTITY:" + entity_id)
            else:
                spec = ref["new_entity"]
                material = f"{binding_id}|entity|{idx}|{spec['entity_type']}|{spec['canonical_name']}"
                entity_id = "ENT-" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:12].upper()
                candidate = {
                    "entity_id": entity_id,
                    "entity_type": spec["entity_type"],
                    "canonical_name": spec["canonical_name"].strip(),
                    "aliases": sorted({x.strip() for x in spec.get("aliases", []) if isinstance(x, str) and x.strip()}),
                    "identity_notes": spec.get("identity_notes", ""),
                    "created_from_binding_id": binding_id,
                    "created_at": now_iso(),
                }
                prior = registry.get(entity_id)
                if prior is None:
                    store.setdefault("entities", []).append(candidate)
                    registry[entity_id] = candidate
                    changed = True
                elif any(prior.get(k) != candidate.get(k) for k in ("entity_type", "canonical_name", "aliases")):
                    raise RuntimeError("TOPOLOGY_ENTITY_ID_COLLISION")
            resolved.append({
                "entity_id": entity_id,
                "role_code": participant["role_code"],
                "role_label": participant["role_label"].strip(),
            })
        if changed:
            store["entities"].sort(key=lambda x: x["entity_id"])
            store["updated_at"] = now_iso()
        return resolved, store if changed else None

    def _new_matter(self, spec: dict[str, Any], tx: dict[str, Any]) -> dict[str, Any]:
        matter_id = tx["matter_id"]
        fp = self._matter_dir(matter_id) / "MATTER.json"
        if fp.exists() or is_reparse(fp):
            prior = self._load_matter(matter_id)
            if prior.get("created_from_binding_id") != tx["binding_id"] or prior.get("binding_sha256") != tx["binding_sha256"]:
                raise RuntimeError("TOPOLOGY_MATTER_ID_COLLISION")
            return prior
        return {
            "schema_version": 1, "matter_id": matter_id,
            "archive_number": tx["matter_archive_number"], "title": spec["title"].strip(),
            "aliases": sorted({x.strip() for x in spec.get("aliases", []) if isinstance(x, str) and x.strip()}),
            "summary": spec.get("summary", "").strip() if isinstance(spec.get("summary", ""), str) else "",
            "status": spec.get("status", "OPEN"), "entity_ids": [], "proceedings": {},
            "created_from_binding_id": tx["binding_id"], "binding_sha256": tx["binding_sha256"],
            "created_at": now_iso(), "updated_at": now_iso(),
        }

    def _verify_document_ref(self, ref: dict[str, Any], current_case_id: str, current_document_id: str | None, matter_id: str, current_document_sha: str | None = None, current_case_data: dict[str, Any] | None = None) -> dict[str, Any]:
        case_id = current_case_id if ref["case_id"] == "CURRENT_CASE" else ref["case_id"]
        document_id = current_document_id if ref["document_id"] == "CURRENT_DOCUMENT" else ref["document_id"]
        if not document_id:
            raise ValueError("TOPOLOGY_CURRENT_DOCUMENT_UNAVAILABLE")
        case = current_case_data if case_id == current_case_id and isinstance(current_case_data, dict) else self.archive._load_case(case_id)
        bound_matter, _ = self._case_link(case)
        if case_id != current_case_id and bound_matter != matter_id:
            raise ValueError("TOPOLOGY_TRIGGER_DOCUMENT_CROSS_MATTER_FORBIDDEN:" + case_id)
        if case_id == current_case_id and bound_matter not in {None, matter_id}:
            raise ValueError("TOPOLOGY_CASE_ALREADY_BOUND_TO_OTHER_MATTER")
        docs = []
        for item in case.get("documents", []):
            if not isinstance(item, dict):
                continue
            item_id = item.get("document_id")
            if not item_id and self.archive._is_legacy_case(case):
                item_id = self.legacy_document_id(case_id, item)
            if item_id == document_id:
                docs.append(item)
        if len(docs) == 1:
            digest = docs[0].get("sha256")
        elif case_id == current_case_id and document_id == current_document_id and isinstance(current_document_sha, str):
            digest = current_document_sha
        else:
            raise ValueError("TOPOLOGY_TRIGGER_DOCUMENT_NOT_FOUND:" + case_id + ":" + str(document_id))
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            raise ValueError("TOPOLOGY_TRIGGER_DOCUMENT_SHA_INVALID:" + case_id + ":" + str(document_id))
        return {"case_id": case_id, "document_id": document_id, "sha256": digest.lower(), "reason": ref["reason"].strip()}

    def _build_transaction_plan(self, case: dict[str, Any], binding: dict[str, Any], tx: dict[str, Any], current_document_id: str | None, current_document_sha: str | None) -> dict[str, Any]:
        matter_spec = binding["matter"]
        matter = self._new_matter(matter_spec["new_matter"], tx) if matter_spec["mode"] == "NEW" else self._load_matter(matter_spec["matter_id"])
        current_matter, current_proc = self._case_link(case)
        if current_matter not in {None, matter["matter_id"]}:
            raise ValueError("TOPOLOGY_CASE_ALREADY_BOUND_TO_OTHER_MATTER")
        proceeding_spec = binding["proceeding"]
        planned_entities = self._entities()
        if proceeding_spec["mode"] == "EXISTING":
            proceeding_id = proceeding_spec["proceeding_id"]
            proceeding = matter.get("proceedings", {}).get(proceeding_id)
            if not isinstance(proceeding, dict):
                raise ValueError("TOPOLOGY_PROCEEDING_NOT_IN_MATTER:" + proceeding_id)
            if current_proc not in {None, proceeding_id}:
                raise ValueError("TOPOLOGY_CASE_ALREADY_BOUND_TO_OTHER_PROCEEDING")
            if case["case_id"] not in proceeding.setdefault("case_ids", []):
                proceeding["case_ids"].append(case["case_id"])
        else:
            newp = proceeding_spec["new_proceeding"]
            proceeding_id = tx["proceeding_id"]
            if current_proc not in {None, proceeding_id}:
                raise ValueError("TOPOLOGY_CASE_ALREADY_BOUND_TO_OTHER_PROCEEDING")
            prior = matter.get("proceedings", {}).get(proceeding_id)
            if prior is not None:
                if prior.get("created_from_binding_id") != tx["binding_id"] or prior.get("binding_sha256") != tx["binding_sha256"]:
                    raise RuntimeError("TOPOLOGY_PROCEEDING_ID_COLLISION")
                proceeding = prior
            else:
                participants, entity_store = self._resolve_entities(newp["participants"], tx["binding_id"])
                if entity_store is not None:
                    planned_entities = entity_store
                relations = []
                for rel in newp.get("relations", []):
                    target = rel["target_proceeding_id"]
                    if target == proceeding_id:
                        raise ValueError("TOPOLOGY_SELF_RELATION_FORBIDDEN")
                    if target not in matter.get("proceedings", {}):
                        raise ValueError("TOPOLOGY_RELATION_TARGET_NOT_IN_MATTER:" + target)
                    relations.append({"relation_type": rel["relation_type"], "target_proceeding_id": target, "reason": rel["reason"].strip()})
                refs = [self._verify_document_ref(x, case["case_id"], current_document_id, matter["matter_id"], current_document_sha, case) for x in newp.get("trigger_document_refs", [])]
                proceeding = {
                    "proceeding_id": proceeding_id, "archive_number": tx["proceeding_archive_number"],
                    "proceeding_type": newp["proceeding_type"], "title": newp["title"].strip(),
                    "status": newp["status"].strip(),
                    "external_case_numbers": list(dict.fromkeys(newp.get("external_case_numbers", []))),
                    "participants": participants, "relations": relations, "trigger_document_refs": refs,
                    "case_ids": [case["case_id"]], "created_from_binding_id": tx["binding_id"],
                    "binding_sha256": tx["binding_sha256"], "created_at": now_iso(), "updated_at": now_iso(),
                }
                matter.setdefault("proceedings", {})[proceeding_id] = proceeding
        entity_ids = set(matter.get("entity_ids", []))
        for p in proceeding.get("participants", []):
            if isinstance(p, dict) and p.get("entity_id"):
                entity_ids.add(p["entity_id"])
        matter["entity_ids"] = sorted(entity_ids)
        matter["updated_at"] = now_iso()
        planned_case = None
        if not self.archive._is_legacy_case(case):
            planned_case = json.loads(json.dumps(case, ensure_ascii=False))
            planned_case.update({"matter_id": matter["matter_id"], "matter_archive_number": matter["archive_number"],
                                 "proceeding_id": proceeding["proceeding_id"], "proceeding_archive_number": proceeding["archive_number"]})
        row = dict(tx)
        row["planned_matter"] = matter
        row["planned_entities"] = planned_entities
        row["planned_case"] = planned_case
        row["plan_sha256"] = canonical_sha({"binding_sha256": row["binding_sha256"], "planned_matter": matter,
                                            "planned_entities": planned_entities, "planned_case": planned_case})
        row["updated_at"] = now_iso()
        return row

    def _persist_planned_topology(self, row: dict[str, Any], mark_state: bool = True) -> dict[str, Any]:
        self._validate_transaction_plan(row)
        matter = row["planned_matter"]
        self._validate_persist_paths(matter)
        safe_leaf(self.entity_path, "ENTITY_REGISTRY_REPARSE_POINT")
        atomic_json(self.entity_path, row["planned_entities"])
        self._save_matter(matter)
        if mark_state:
            row = dict(row)
            row["state"] = "TOPOLOGY_APPLIED"
            row["updated_at"] = now_iso()
            self._store_transaction(row)
        return row

    def bind_case_unlocked(self, case: dict[str, Any], binding: dict[str, Any], binding_id: str | None = None, current_document_id: str | None = None, current_document_sha: str | None = None, dry_run: bool = False) -> dict[str, Any]:
        errors = validate_topology_binding(binding)
        if errors:
            raise ValueError("TOPOLOGY_BINDING_INVALID:" + "|".join(errors))
        bid = self._binding_id(case["case_id"], binding, binding_id)
        tx = self._transaction_for_binding(case, binding, bid, persist=False)
        if tx.get("planned_matter"):
            self._validate_transaction_plan(tx)
            row = tx
            if tx.get("state") == "COMMITTED":
                self._verify_committed_effect(tx, case)
                return {"binding_id": bid, "binding_sha256": row["binding_sha256"],
                    "matter_id": row["matter_id"], "matter_archive_number": row["matter_archive_number"],
                    "proceeding_id": row["proceeding_id"], "proceeding_archive_number": row["proceeding_archive_number"]}
        else:
            row = self._build_transaction_plan(case, binding, tx, current_document_id, current_document_sha)
        self._validate_persist_paths(row["planned_matter"])
        if not dry_run:
            if not tx.get("planned_matter"):
                self._store_transaction(row)
            row = self._persist_planned_topology(row)
            if not self.archive._is_legacy_case(case):
                planned_case = row.get("planned_case") or {}
                for key in ("matter_id", "matter_archive_number", "proceeding_id", "proceeding_archive_number"):
                    case[key] = planned_case[key]
        return {
            "binding_id": bid, "binding_sha256": row["binding_sha256"],
            "matter_id": row["matter_id"], "matter_archive_number": row["matter_archive_number"],
            "proceeding_id": row["proceeding_id"], "proceeding_archive_number": row["proceeding_archive_number"],
        }

    def _validate_persist_paths(self, matter: dict[str, Any]) -> None:
        d = self._matter_dir(matter["matter_id"])
        for leaf, code in ((d / "MATTER.json", "MATTER_JSON_REPARSE_POINT"), (d / "MATTER.md", "MATTER_MD_REPARSE_POINT")):
            if is_reparse(leaf):
                raise RuntimeError(code)
        proceedings_root = d / "03-Proceedings"
        if is_reparse(proceedings_root):
            raise RuntimeError("PROCEEDINGS_ROOT_REPARSE_POINT")
        for proceeding in matter.get("proceedings", {}).values():
            if not isinstance(proceeding, dict):
                continue
            folder = safe_name(proceeding["archive_number"] + " - " + proceeding["proceeding_type"] + " - " + proceeding["title"])
            pd = proceedings_root / folder
            if is_reparse(pd):
                raise RuntimeError("PROCEEDING_DIRECTORY_REPARSE_POINT")
            for leaf, code in ((pd / "PROCEEDING.json", "PROCEEDING_JSON_REPARSE_POINT"), (pd / "PROCEEDING.md", "PROCEEDING_MD_REPARSE_POINT")):
                if is_reparse(leaf):
                    raise RuntimeError(code)
        for control in (self.entity_path, self.index_path, self.transactions_path, self.legacy_links_path):
            if is_reparse(control):
                raise RuntimeError("MATTER_CONTROL_REPARSE_POINT")

    def _save_matter(self, matter: dict[str, Any], pending_entity_store: dict[str, Any] | None = None) -> None:
        if pending_entity_store is not None:
            raise RuntimeError("TOPOLOGY_ENTITY_PERSISTENCE_MUST_USE_TRANSACTION")
        self._validate_persist_paths(matter)
        d = self._matter_dir(matter["matter_id"])
        d.mkdir(parents=True, exist_ok=True)
        matter_json, matter_md = d / "MATTER.json", d / "MATTER.md"
        safe_leaf(matter_json, "MATTER_JSON_REPARSE_POINT")
        safe_leaf(matter_md, "MATTER_MD_REPARSE_POINT")
        atomic_json(matter_json, matter)
        atomic_text(matter_md, self._render_matter(matter))
        proceedings_root = d / "03-Proceedings"
        if is_reparse(proceedings_root):
            raise RuntimeError("PROCEEDINGS_ROOT_REPARSE_POINT")
        proceedings_root.mkdir(exist_ok=True)
        for proceeding in matter.get("proceedings", {}).values():
            if not isinstance(proceeding, dict):
                continue
            folder = safe_name(proceeding["archive_number"] + " - " + proceeding["proceeding_type"] + " - " + proceeding["title"])
            pd = proceedings_root / folder
            if is_reparse(pd):
                raise RuntimeError("PROCEEDING_DIRECTORY_REPARSE_POINT")
            pd.mkdir(exist_ok=True)
            pj, pm = pd / "PROCEEDING.json", pd / "PROCEEDING.md"
            safe_leaf(pj, "PROCEEDING_JSON_REPARSE_POINT")
            safe_leaf(pm, "PROCEEDING_MD_REPARSE_POINT")
            atomic_json(pj, proceeding)
            atomic_text(pm, self._render_proceeding(proceeding))
        index = self._index()
        rows = [x for x in index.get("matters", []) if isinstance(x, dict) and x.get("matter_id") != matter["matter_id"]]
        rows.append({"matter_id": matter["matter_id"], "archive_number": matter["archive_number"],
                     "title": matter["title"], "aliases": matter.get("aliases", []),
                     "entity_ids": matter.get("entity_ids", []), "proceeding_ids": sorted(matter.get("proceedings", {})),
                     "status": matter.get("status"), "updated_at": matter.get("updated_at")})
        rows.sort(key=lambda x: (x.get("archive_number", ""), x.get("matter_id", "")))
        safe_leaf(self.index_path, "MATTER_INDEX_REPARSE_POINT")
        atomic_json(self.index_path, {"schema_version": 1, "updated_at": now_iso(), "matters": rows})

    def _render_matter(self, matter: dict[str, Any]) -> str:
        entities = {x["entity_id"]: x for x in self._entities().get("entities", []) if isinstance(x, dict) and x.get("entity_id")}
        out = [
            f"# موضوع مادر: {matter.get('title','')}", "",
            f"- شماره بایگانی موضوع: `{matter.get('archive_number','')}`",
            f"- شناسه موضوع: `{matter.get('matter_id','')}`",
            f"- وضعیت: {matter.get('status','')}", "",
            "## اشخاص و نهادهای مرتبط", "",
        ]
        for entity_id in matter.get("entity_ids", []):
            entity = entities.get(entity_id, {})
            out.append(f"- `{entity_id}` — **{entity.get('canonical_name','نامشخص')}** — {entity.get('entity_type','')}")
        if not matter.get("entity_ids"):
            out.append("- ثبت نشده.")
        out += ["", "## رسیدگی‌های مرتبط", ""]
        for proceeding in matter.get("proceedings", {}).values():
            roles = []
            for p in proceeding.get("participants", []):
                entity = entities.get(p.get("entity_id"), {})
                roles.append(f"{entity.get('canonical_name',p.get('entity_id'))}: {p.get('role_label','')}")
            out += [
                f"### {proceeding.get('archive_number')} — {proceeding.get('title')}", "",
                f"- نوع: `{proceeding.get('proceeding_type')}`",
                f"- وضعیت: {proceeding.get('status')}",
                f"- شناسه: `{proceeding.get('proceeding_id')}`",
                f"- نقش‌ها: {'؛ '.join(roles) if roles else 'ثبت نشده'}",
            ]
            for rel in proceeding.get("relations", []):
                out.append(f"- رابطه: `{rel.get('relation_type')}` ← `{rel.get('target_proceeding_id')}` — {rel.get('reason','')}")
            out.append("")
        if not matter.get("proceedings"):
            out.append("- رسیدگی ثبت نشده.\n")
        out += ["---", "نقش هر شخص به رسیدگی تعلق دارد، نه به هویت ثابت شخص.", ""]
        return "\n".join(out)

    def _render_proceeding(self, proceeding: dict[str, Any]) -> str:
        entities = {x["entity_id"]: x for x in self._entities().get("entities", []) if isinstance(x, dict) and x.get("entity_id")}
        out = [
            f"# رسیدگی: {proceeding.get('title','')}", "",
            f"- شماره داخلی: `{proceeding.get('archive_number','')}`",
            f"- شناسه: `{proceeding.get('proceeding_id','')}`",
            f"- نوع: `{proceeding.get('proceeding_type','')}`",
            f"- وضعیت: {proceeding.get('status','')}",
            f"- Case Archive: {', '.join(proceeding.get('case_ids', [])) or 'ثبت نشده'}", "",
            "## نقش اشخاص", "",
        ]
        for p in proceeding.get("participants", []):
            entity = entities.get(p.get("entity_id"), {})
            out.append(f"- **{entity.get('canonical_name',p.get('entity_id'))}** — `{p.get('role_code')}` — {p.get('role_label','')}")
        out += ["", "## روابط با رسیدگی‌های دیگر", ""]
        for rel in proceeding.get("relations", []):
            out.append(f"- `{rel.get('relation_type')}` → `{rel.get('target_proceeding_id')}` — {rel.get('reason','')}")
        if not proceeding.get("relations"):
            out.append("- ثبت نشده.")
        out += ["", "## اسناد محرک/مرتبط", ""]
        for ref in proceeding.get("trigger_document_refs", []):
            out.append(f"- `{ref.get('case_id')} / {ref.get('document_id')}` — SHA-256 `{ref.get('sha256') or 'ثبت نشده'}` — {ref.get('reason','')}")
        if not proceeding.get("trigger_document_refs"):
            out.append("- ثبت نشده.")
        return "\n".join(out) + "\n"

    def inventory(self) -> dict[str, Any]:
        for leaf, code in ((self.entity_path, "ENTITY_REGISTRY_REPARSE_POINT"), (self.index_path, "MATTER_INDEX_REPARSE_POINT"),
                           (self.transactions_path, "MATTER_TRANSACTIONS_REPARSE_POINT"), (self.legacy_links_path, "LEGACY_TOPOLOGY_LINKS_REPARSE_POINT")):
            safe_leaf(leaf, code, required=True)
        controls = {
            "entity_registry_sha256": hashlib.sha256(self.entity_path.read_bytes()).hexdigest(),
            "matter_index_sha256": hashlib.sha256(self.index_path.read_bytes()).hexdigest(),
            "transactions_sha256": hashlib.sha256(self.transactions_path.read_bytes()).hexdigest(),
            "legacy_links_sha256": hashlib.sha256(self.legacy_links_path.read_bytes()).hexdigest(),
        }
        matters = []
        for row in self._index().get("matters", []):
            if not isinstance(row, dict) or not MATTER_ID_RE.fullmatch(str(row.get("matter_id") or "")):
                continue
            matter_id = row["matter_id"]
            matter = self._load_matter(matter_id)
            self._validate_persist_paths(matter)
            d = self._matter_dir(matter_id)
            mj, mm = d / "MATTER.json", d / "MATTER.md"
            safe_leaf(mj, "MATTER_JSON_REPARSE_POINT", required=True)
            safe_leaf(mm, "MATTER_MD_REPARSE_POINT", required=True)
            record = {"matter_id": matter_id, "archive_number": matter.get("archive_number"),
                      "matter_json_sha256": hashlib.sha256(mj.read_bytes()).hexdigest(),
                      "matter_md_sha256": hashlib.sha256(mm.read_bytes()).hexdigest(), "proceedings": []}
            for proceeding in matter.get("proceedings", {}).values():
                if not isinstance(proceeding, dict):
                    continue
                folder = safe_name(proceeding["archive_number"] + " - " + proceeding["proceeding_type"] + " - " + proceeding["title"])
                pd = d / "03-Proceedings" / folder
                pj, pm = pd / "PROCEEDING.json", pd / "PROCEEDING.md"
                safe_leaf(pj, "PROCEEDING_JSON_REPARSE_POINT", required=True)
                safe_leaf(pm, "PROCEEDING_MD_REPARSE_POINT", required=True)
                record["proceedings"].append({"proceeding_id": proceeding.get("proceeding_id"),
                    "proceeding_json_sha256": hashlib.sha256(pj.read_bytes()).hexdigest(),
                    "proceeding_md_sha256": hashlib.sha256(pm.read_bytes()).hexdigest()})
            record["proceedings"].sort(key=lambda x: str(x.get("proceeding_id")))
            matters.append(record)
        matters.sort(key=lambda x: str(x.get("matter_id")))
        snapshot = {"schema_version": 2, "controls": controls, "matters": matters}
        snapshot["inventory_sha256"] = canonical_sha(snapshot)
        return snapshot

    def get(self, matter_id: str) -> dict[str, Any]:
        matter = self._load_matter(matter_id)
        d = self._matter_dir(matter_id)
        md = d / "MATTER.md"
        safe_leaf(md, "MATTER_MD_REPARSE_POINT", required=True)
        return {"matter": matter, "matter_md": md.read_text(encoding="utf-8"), "matter_dir": str(d)}

    def search(self, query: str) -> list[dict[str, Any]]:
        needle = norm(query)
        if not needle:
            raise ValueError("MATTER_SEARCH_QUERY_REQUIRED")
        entities = {x["entity_id"]: x for x in self._entities().get("entities", []) if isinstance(x, dict) and x.get("entity_id")}
        hits = []
        for row in self._index().get("matters", []):
            if not isinstance(row, dict):
                continue
            matter = self._load_matter(row["matter_id"])
            values = [matter.get("matter_id", ""), matter.get("archive_number", ""), matter.get("title", ""), matter.get("summary", "")]
            values.extend(matter.get("aliases", []))
            for entity_id in matter.get("entity_ids", []):
                entity = entities.get(entity_id, {})
                values.extend([entity_id, entity.get("canonical_name", "")])
                values.extend(entity.get("aliases", []))
            for p in matter.get("proceedings", {}).values():
                if not isinstance(p, dict):
                    continue
                values.extend([p.get("proceeding_id", ""), p.get("archive_number", ""), p.get("title", ""), p.get("proceeding_type", "")])
                values.extend(p.get("external_case_numbers", []))
                values.extend(p.get("case_ids", []))
            blob = norm(" ".join(str(x) for x in values if x))
            if needle in blob:
                hits.append({"matter_id": matter["matter_id"], "archive_number": matter["archive_number"], "title": matter["title"], "status": matter.get("status"), "proceeding_count": len(matter.get("proceedings", {}))})
        return hits


    def verify(self, matter_id: str) -> dict[str, Any]:
        matter = self._load_matter(matter_id)
        self._validate_persist_paths(matter)
        entities = {x.get("entity_id"): x for x in self._entities().get("entities", []) if isinstance(x, dict)}
        errors: list[str] = []
        for entity_id in matter.get("entity_ids", []):
            entity = entities.get(entity_id)
            if not isinstance(entity, dict):
                errors.append("MATTER_ENTITY_MISSING:" + str(entity_id)); continue
            if any(k in entity for k in ("role", "role_code", "role_label", "proceeding_role")):
                errors.append("ENTITY_GLOBAL_ROLE_FORBIDDEN:" + str(entity_id))
        proceedings = matter.get("proceedings", {})
        if not isinstance(proceedings, dict):
            return {"ok": False, "errors": ["MATTER_PROCEEDINGS_INVALID"], "matter_id": matter_id}
        d = self._matter_dir(matter_id)
        for pid, proceeding in proceedings.items():
            if not PROCEEDING_ID_RE.fullmatch(pid) or not isinstance(proceeding, dict) or proceeding.get("proceeding_id") != pid:
                errors.append("PROCEEDING_ID_INVALID:" + str(pid)); continue
            folder = safe_name(proceeding["archive_number"] + " - " + proceeding["proceeding_type"] + " - " + proceeding["title"])
            pd = d / "03-Proceedings" / folder
            safe_leaf(pd / "PROCEEDING.json", "PROCEEDING_JSON_REPARSE_POINT", required=True)
            safe_leaf(pd / "PROCEEDING.md", "PROCEEDING_MD_REPARSE_POINT", required=True)
            for participant in proceeding.get("participants", []):
                if not isinstance(participant, dict) or participant.get("entity_id") not in entities:
                    errors.append("PROCEEDING_ENTITY_MISSING:" + pid)
            for rel in proceeding.get("relations", []):
                if not isinstance(rel, dict) or rel.get("target_proceeding_id") not in proceedings:
                    errors.append("PROCEEDING_RELATION_TARGET_MISSING:" + pid)
            for case_id in proceeding.get("case_ids", []):
                try:
                    case = self.archive._load_case(case_id)
                except Exception:
                    errors.append("PROCEEDING_CASE_MISSING:" + pid + ":" + str(case_id)); continue
                linked_matter, linked_proc = self._case_link(case)
                if linked_matter != matter_id or linked_proc != pid:
                    errors.append("PROCEEDING_CASE_BINDING_MISMATCH:" + pid + ":" + str(case_id))
            for ref in proceeding.get("trigger_document_refs", []):
                if not isinstance(ref, dict):
                    errors.append("TRIGGER_DOCUMENT_REF_INVALID:" + pid); continue
                try:
                    case = self.archive._load_case(ref.get("case_id", ""))
                except Exception:
                    errors.append("TRIGGER_DOCUMENT_CASE_MISSING:" + pid); continue
                linked_matter, _ = self._case_link(case)
                if linked_matter != matter_id:
                    errors.append("TRIGGER_DOCUMENT_CROSS_MATTER:" + pid); continue
                docs = []
                for item in case.get("documents", []):
                    if not isinstance(item, dict):
                        continue
                    item_id = item.get("document_id")
                    if not item_id and self.archive._is_legacy_case(case):
                        item_id = self.legacy_document_id(case["case_id"], item)
                    if item_id == ref.get("document_id"):
                        docs.append(item)
                if len(docs) != 1 or str(docs[0].get("sha256") or "").casefold() != str(ref.get("sha256") or "").casefold():
                    errors.append("TRIGGER_DOCUMENT_HASH_MISMATCH:" + pid)
        return {"ok": not errors, "errors": errors, "matter_id": matter_id,
                "proceeding_count": len(proceedings), "entity_count": len(matter.get("entity_ids", []))}

    def entity_search(self, query: str) -> list[dict[str, Any]]:
        needle = norm(query)
        if not needle:
            raise ValueError("ENTITY_SEARCH_QUERY_REQUIRED")
        out = []
        for entity in self._entities().get("entities", []):
            if not isinstance(entity, dict):
                continue
            blob = norm(" ".join([entity.get("entity_id", ""), entity.get("canonical_name", ""), *entity.get("aliases", [])]))
            if needle in blob:
                out.append(dict(entity))
        return out
