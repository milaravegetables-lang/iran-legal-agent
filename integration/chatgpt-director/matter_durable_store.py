from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import matter_store as base
from durable_mutation import DurableMutationStore, canonical_sha256
from matter_topology import validate_topology_binding


class MatterTopologyStore(base.MatterTopologyStore):
    """Matter topology with DurableMutation as the transaction authority."""

    APPLICATION = "MATTER_TOPOLOGY_BINDING_V2"
    TX_PREFIX = "DM-MATTER-"

    def __init__(self, archive: Any):
        self.archive = archive
        self.root = archive.root
        self._path_guard = archive._durable
        self.matters_root = self.root / "MATTERS"
        if base.is_reparse(self.matters_root):
            raise RuntimeError("MATTERS_ROOT_REPARSE_POINT")
        self._ensure_dir(self.matters_root)
        self.entity_path = self.root / "ENTITY-REGISTRY.json"
        self.index_path = self.root / "MATTER-INDEX.json"
        self.transactions_path = self.root / "MATTER-TRANSACTIONS.json"
        self.legacy_links_path = self.root / "LEGACY-TOPOLOGY-LINKS.json"
        for control in (self.entity_path, self.index_path, self.transactions_path, self.legacy_links_path):
            if base.is_reparse(control):
                raise RuntimeError("MATTER_CONTROL_REPARSE_POINT")
        if not self.entity_path.exists():
            self._secure_json(self.entity_path, {"schema_version": 1, "updated_at": base.now_iso(), "entities": []}, "ENTITY_REGISTRY")
        if not self.index_path.exists():
            self._secure_json(self.index_path, {"schema_version": 1, "updated_at": base.now_iso(), "matters": []}, "MATTER_INDEX")
        if not self.transactions_path.exists():
            self._secure_json(self.transactions_path, {"schema_version": 2, "authority": "DURABLE_MUTATION", "updated_at": base.now_iso(), "transactions": []}, "MATTER_TRANSACTIONS")
        if not self.legacy_links_path.exists():
            self._secure_json(self.legacy_links_path, {"schema_version": 1, "updated_at": base.now_iso(), "links": []}, "LEGACY_TOPOLOGY_LINKS")
        self.plans_root = self.root / ".matter-plans"
        self.intents_root = self.root / ".matter-intents"
        for folder, code in ((self.plans_root, "MATTER_PLANS_ROOT_REPARSE_POINT"), (self.intents_root, "MATTER_INTENTS_ROOT_REPARSE_POINT")):
            if base.is_reparse(folder):
                raise RuntimeError(code)
            self._ensure_dir(folder)
            if base.is_reparse(folder):
                raise RuntimeError(code)
        self._durable = DurableMutationStore(
            self.root / ".matter-durable",
            managed_roots={"case": self.root},
            source_roots={"plans": self.plans_root},
            recover_on_init=False,
        )
        self._recover_transactions()

    def _ensure_dir(self, path: Path) -> None:
        self._path_guard._ensure_directory_under_root_safe(self.root, path)

    def _secure_json(self, path: Path, data: Any, label: str) -> None:
        self._ensure_dir(path.parent)
        with self._path_guard._pin_directory_chain(self.root, path.parent):
            base.safe_leaf(path, label + "_REPARSE_POINT")
            base.atomic_json(path, data)
            self._path_guard._flush_directory_strict(path.parent)

    def _secure_text(self, path: Path, text: str, label: str) -> None:
        self._ensure_dir(path.parent)
        with self._path_guard._pin_directory_chain(self.root, path.parent):
            base.safe_leaf(path, label + "_REPARSE_POINT")
            base.atomic_text(path, text)
            self._path_guard._flush_directory_strict(path.parent)

    def _save_transactions(self, store: dict[str, Any]) -> None:
        store["updated_at"] = base.now_iso()
        self._secure_json(self.transactions_path, store, "MATTER_TRANSACTIONS")

    def _save_legacy_links(self, store: dict[str, Any]) -> None:
        store["updated_at"] = base.now_iso()
        self._secure_json(self.legacy_links_path, store, "LEGACY_TOPOLOGY_LINKS")

    def _durable_tx_id(self, binding_id: str) -> str:
        digest = hashlib.sha256(binding_id.encode("utf-8")).hexdigest()[:32].upper()
        return self.TX_PREFIX + digest

    def _intent_name(self, binding_id: str) -> str:
        digest = hashlib.sha256(binding_id.encode("utf-8")).hexdigest()[:32].upper()
        return "INTENT-" + digest + ".json"

    def _intent_source(self, binding_id: str) -> Path:
        return self.plans_root / self._intent_name(binding_id)

    def _intent_destination(self, binding_id: str) -> Path:
        return self.intents_root / self._intent_name(binding_id)

    @staticmethod
    def _doc_sha(value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", value):
            raise ValueError("TOPOLOGY_CURRENT_DOCUMENT_SHA_INVALID")
        return value.casefold()

    @staticmethod
    def _uses_current_document(binding: dict[str, Any]) -> bool:
        proceeding = binding.get("proceeding", {}) if isinstance(binding, dict) else {}
        if proceeding.get("mode") != "NEW":
            return False
        newp = proceeding.get("new_proceeding", {})
        refs = newp.get("trigger_document_refs", []) if isinstance(newp, dict) else []
        return any(isinstance(ref, dict) and ref.get("document_id") == "CURRENT_DOCUMENT" for ref in refs)

    def _binding_fingerprint(self, binding: dict[str, Any], current_document_id: str | None, current_document_sha: str | None) -> str:
        uses_current = self._uses_current_document(binding)
        return base.canonical_sha({
            "binding": binding,
            "resolved_current_document": {
                "document_id": current_document_id if uses_current else None,
                "sha256": self._doc_sha(current_document_sha) if uses_current else None,
            },
        })
    def _intent_request_context(self, row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        request = {
            "application": self.APPLICATION,
            "binding_id": row["binding_id"],
            "case_id": row["case_id"],
            "binding_sha256": row["binding_sha256"],
        }
        context = {
            "application": self.APPLICATION,
            "binding_id": row["binding_id"],
            "case_id": row["case_id"],
            "binding_sha256": row["binding_sha256"],
            "plan_sha256": row["plan_sha256"],
            "current_document_id": row.get("current_document_id"),
            "current_document_sha256": row.get("current_document_sha256"),
            "intent_sha256": canonical_sha256(row),
        }
        return request, context

    def _write_plan_source(self, row: dict[str, Any]) -> Path:
        path = self._intent_source(row["binding_id"])
        if base.is_reparse(path):
            raise RuntimeError("MATTER_PLAN_SOURCE_REPARSE_POINT")
        if path.exists():
            prior = json.loads(path.read_text(encoding="utf-8"))
            if canonical_sha256(prior) != canonical_sha256(row):
                raise RuntimeError("MATTER_PLAN_SOURCE_COLLISION")
        else:
            self._secure_json(path, row, "MATTER_PLAN_SOURCE")
        return path

    @staticmethod
    def _file_sha(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    def _ensure_durable_intent(self, row: dict[str, Any]) -> dict[str, Any]:
        source = self._write_plan_source(row)
        request, context = self._intent_request_context(row)
        tx_id = self._durable_tx_id(row["binding_id"])
        destination = self._intent_destination(row["binding_id"])
        self._durable.plan_file(
            tx_id, request, context,
            source_path=source,
            expected_sha256=self._file_sha(source),
            expected_size=source.stat().st_size,
            destination_path=destination,
        )
        self._durable.materialize(tx_id, request=request, resolved_context=context)
        return self._load_durable_intent(row["binding_id"],
            expected_binding_sha=row["binding_sha256"],
            current_document_id=row.get("current_document_id"),
            current_document_sha=row.get("current_document_sha256"),
        )

    def _load_durable_intent(self, binding_id: str, *, expected_binding_sha: str | None = None,
                             current_document_id: str | None = None, current_document_sha: str | None = None,
                             enforce_document_context: bool = False) -> dict[str, Any]:
        tx_id = self._durable_tx_id(binding_id)
        if not self._durable.transaction_exists(tx_id):
            raise RuntimeError("TOPOLOGY_DURABLE_INTENT_NOT_FOUND")
        tx = self._durable.get_transaction(tx_id)
        request = tx.get("request") if isinstance(tx, dict) else None
        context = tx.get("resolved_context") if isinstance(tx, dict) else None
        if not isinstance(request, dict) or not isinstance(context, dict):
            raise RuntimeError("TOPOLOGY_DURABLE_INTENT_INVALID")
        if request.get("application") != self.APPLICATION or context.get("application") != self.APPLICATION:
            raise RuntimeError("TOPOLOGY_DURABLE_INTENT_APPLICATION_MISMATCH")
        if request.get("binding_id") != binding_id or context.get("binding_id") != binding_id:
            raise RuntimeError("TOPOLOGY_DURABLE_INTENT_BINDING_MISMATCH")
        if expected_binding_sha is not None and context.get("binding_sha256") != expected_binding_sha:
            raise RuntimeError("TOPOLOGY_BINDING_REPLAY_MISMATCH")
        if enforce_document_context:
            if context.get("current_document_id") != current_document_id:
                raise RuntimeError("TOPOLOGY_DOCUMENT_CONTEXT_REPLAY_MISMATCH")
            if context.get("current_document_sha256") != self._doc_sha(current_document_sha):
                raise RuntimeError("TOPOLOGY_DOCUMENT_CONTEXT_REPLAY_MISMATCH")
        self._durable.materialize(tx_id)
        destination = self._intent_destination(binding_id)
        if base.is_reparse(destination) or not destination.is_file():
            raise RuntimeError("TOPOLOGY_DURABLE_INTENT_FILE_MISSING")
        try:
            row = json.loads(destination.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeError("TOPOLOGY_DURABLE_INTENT_FILE_INVALID") from exc
        if not isinstance(row, dict) or row.get("binding_id") != binding_id:
            raise RuntimeError("TOPOLOGY_DURABLE_INTENT_FILE_INVALID")
        if canonical_sha256(row) != context.get("intent_sha256"):
            raise RuntimeError("TOPOLOGY_DURABLE_INTENT_HASH_MISMATCH")
        if row.get("plan_sha256") != context.get("plan_sha256"):
            raise RuntimeError("TOPOLOGY_DURABLE_PLAN_CONTEXT_MISMATCH")
        projection = [x for x in self._transactions().get("transactions", []) if isinstance(x, dict) and x.get("binding_id") == binding_id]
        if len(projection) > 1:
            raise RuntimeError("TOPOLOGY_TRANSACTION_DUPLICATE_ID")
        if projection:
            prior = projection[0]
            for key in ("binding_sha256", "plan_sha256", "case_id", "matter_id", "proceeding_id", "durable_transaction_id"):
                expected = tx_id if key == "durable_transaction_id" else row.get(key)
                if prior.get(key) != expected:
                    raise RuntimeError("TOPOLOGY_PROJECTION_DURABLE_MISMATCH")
        row = json.loads(json.dumps(row, ensure_ascii=False))
        row["state"] = tx.get("state")
        row["durable_transaction_id"] = tx_id
        return row
    def _persist_planned_topology(self, row: dict[str, Any], mark_state: bool = True) -> dict[str, Any]:
        self._validate_transaction_plan(row)
        matter = row["planned_matter"]
        self._validate_persist_paths(matter)
        self._secure_json(self.entity_path, row["planned_entities"], "ENTITY_REGISTRY")
        self._save_matter(matter)
        if mark_state:
            row = dict(row)
            row["state"] = "TOPOLOGY_APPLIED"
            row["updated_at"] = base.now_iso()
            self._store_transaction(row)
        return row

    def _save_matter(self, matter: dict[str, Any], pending_entity_store: dict[str, Any] | None = None) -> None:
        if pending_entity_store is not None:
            raise RuntimeError("TOPOLOGY_ENTITY_PERSISTENCE_MUST_USE_TRANSACTION")
        self._validate_persist_paths(matter)
        d = self._matter_dir(matter["matter_id"])
        self._ensure_dir(d)
        self._secure_json(d / "MATTER.json", matter, "MATTER_JSON")
        self._secure_text(d / "MATTER.md", self._render_matter(matter), "MATTER_MD")
        proceedings_root = d / "03-Proceedings"
        self._ensure_dir(proceedings_root)
        for proceeding in matter.get("proceedings", {}).values():
            if not isinstance(proceeding, dict):
                continue
            folder = base.safe_name(proceeding["archive_number"] + " - " + proceeding["proceeding_type"] + " - " + proceeding["title"])
            pd = proceedings_root / folder
            self._ensure_dir(pd)
            self._secure_json(pd / "PROCEEDING.json", proceeding, "PROCEEDING_JSON")
            self._secure_text(pd / "PROCEEDING.md", self._render_proceeding(proceeding), "PROCEEDING_MD")
        index = self._index()
        rows = [x for x in index.get("matters", []) if isinstance(x, dict) and x.get("matter_id") != matter["matter_id"]]
        rows.append({"matter_id": matter["matter_id"], "archive_number": matter["archive_number"],
                     "title": matter["title"], "aliases": matter.get("aliases", []),
                     "entity_ids": matter.get("entity_ids", []), "proceeding_ids": sorted(matter.get("proceedings", {})),
                     "status": matter.get("status"), "updated_at": matter.get("updated_at")})
        rows.sort(key=lambda x: (x.get("archive_number", ""), x.get("matter_id", "")))
        self._secure_json(self.index_path, {"schema_version": 1, "updated_at": base.now_iso(), "matters": rows}, "MATTER_INDEX")

    def _store_transaction(self, row: dict[str, Any]) -> None:
        tx_id = self._durable_tx_id(row["binding_id"])
        if not self._durable.transaction_exists(tx_id):
            raise RuntimeError("TOPOLOGY_PROJECTION_WITHOUT_DURABLE_INTENT")
        durable = self._load_durable_intent(row["binding_id"])
        if durable.get("binding_sha256") != row.get("binding_sha256") or durable.get("plan_sha256") != row.get("plan_sha256"):
            raise RuntimeError("TOPOLOGY_PROJECTION_DURABLE_MISMATCH")
        store = self._transactions()
        rows = [x for x in store.get("transactions", []) if isinstance(x, dict) and x.get("binding_id") != row["binding_id"]]
        projection = {k: v for k, v in row.items() if k != "planned_case"}
        projection["durable_transaction_id"] = tx_id
        rows.append(projection)
        rows.sort(key=lambda x: str(x.get("binding_id")))
        store["schema_version"] = 2
        store["authority"] = "DURABLE_MUTATION"
        store["transactions"] = rows
        self._save_transactions(store)

    def _transaction_for_binding(self, case: dict[str, Any], binding: dict[str, Any], bid: str,
                                 persist: bool, current_document_id: str | None = None,
                                 current_document_sha: str | None = None) -> dict[str, Any]:
        uses_current = self._uses_current_document(binding)
        effective_document_id = current_document_id if uses_current else None
        effective_document_sha = current_document_sha if uses_current else None
        fingerprint = self._binding_fingerprint(binding, effective_document_id, effective_document_sha)
        tx_id = self._durable_tx_id(bid)
        if self._durable.transaction_exists(tx_id):
            return self._load_durable_intent(
                bid, expected_binding_sha=fingerprint,
                current_document_id=effective_document_id,
                current_document_sha=effective_document_sha,
                enforce_document_context=True,
            )
        projection = [x for x in self._transactions().get("transactions", []) if isinstance(x, dict) and x.get("binding_id") == bid]
        if projection:
            raise RuntimeError("TOPOLOGY_PROJECTION_WITHOUT_DURABLE_INTENT")
        identity_day = self._identity_day(case, binding)
        if not base.DAY_RE.fullmatch(identity_day):
            raise RuntimeError("TOPOLOGY_IDENTITY_DAY_INVALID")
        matter_spec = binding["matter"]
        tx_store = self._transactions()
        if matter_spec["mode"] == "EXISTING":
            matter = self._load_matter(matter_spec["matter_id"])
            matter_id, matter_archive = matter["matter_id"], matter["archive_number"]
        else:
            matter_id = "MATTER-" + identity_day + "-" + hashlib.sha256((bid + "|matter").encode("utf-8")).hexdigest()[:8].upper()
            matter, matter_archive = {"proceedings": {}}, self._matter_archive_number(int(identity_day[:4]), tx_store)
        proceeding_spec = binding["proceeding"]
        if proceeding_spec["mode"] == "EXISTING":
            proceeding_id = proceeding_spec["proceeding_id"]
            proceeding = matter.get("proceedings", {}).get(proceeding_id)
            if not isinstance(proceeding, dict):
                raise ValueError("TOPOLOGY_PROCEEDING_NOT_IN_MATTER:" + proceeding_id)
            proceeding_archive = proceeding["archive_number"]
        else:
            proceeding_id = "PR-" + identity_day + "-" + hashlib.sha256((bid + "|proceeding").encode("utf-8")).hexdigest()[:8].upper()
            proceeding_archive = self._proceeding_archive_number(matter_id, matter, tx_store)
        return {
            "binding_id": bid, "binding_sha256": fingerprint, "case_id": case["case_id"],
            "legacy_case": bool(self.archive._is_legacy_case(case)), "identity_day": identity_day,
            "matter_id": matter_id, "matter_archive_number": matter_archive,
            "proceeding_id": proceeding_id, "proceeding_archive_number": proceeding_archive,
            "current_document_id": effective_document_id,
            "current_document_sha256": self._doc_sha(effective_document_sha),
            "state": "PENDING", "created_at": base.now_iso(), "updated_at": base.now_iso(),
        }
    @staticmethod
    def _stable_proceeding(value: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in value.items() if k not in {"case_ids", "updated_at"}}

    def _verify_committed_effect(self, row: dict[str, Any], case: dict[str, Any]) -> None:
        self._validate_transaction_plan(row)
        matter = self._load_matter(row["matter_id"])
        planned_matter = row.get("planned_matter")
        if not isinstance(planned_matter, dict):
            raise RuntimeError("TOPOLOGY_COMMITTED_PLAN_MISSING")
        actual_proceeding = matter.get("proceedings", {}).get(row["proceeding_id"])
        planned_proceeding = planned_matter.get("proceedings", {}).get(row["proceeding_id"])
        if not isinstance(actual_proceeding, dict) or not isinstance(planned_proceeding, dict):
            raise RuntimeError("TOPOLOGY_COMMITTED_PROCEEDING_MISSING")
        if canonical_sha256(self._stable_proceeding(actual_proceeding)) != canonical_sha256(self._stable_proceeding(planned_proceeding)):
            raise RuntimeError("TOPOLOGY_COMMITTED_PROCEEDING_PLAN_MISMATCH")
        if not set(planned_proceeding.get("case_ids", [])).issubset(set(actual_proceeding.get("case_ids", []))):
            raise RuntimeError("TOPOLOGY_COMMITTED_CASE_MEMBERSHIP_MISSING")
        if row["case_id"] not in actual_proceeding.get("case_ids", []):
            raise RuntimeError("TOPOLOGY_COMMITTED_CASE_MEMBERSHIP_MISSING")
        linked_matter, linked_proc = self._case_link(case)
        if linked_matter != row["matter_id"] or linked_proc != row["proceeding_id"]:
            raise RuntimeError("TOPOLOGY_COMMITTED_CASE_LINK_MISMATCH")

        for ref in planned_proceeding.get("trigger_document_refs", []):
            resolved = self._verify_document_ref(
                ref, row["case_id"], row.get("current_document_id"), row["matter_id"],
                row.get("current_document_sha256"), case,
            )
            if canonical_sha256(resolved) != canonical_sha256(ref):
                raise RuntimeError("TOPOLOGY_COMMITTED_TRIGGER_REFERENCE_MISMATCH")
        if matter.get("created_from_binding_id") == row["binding_id"]:
            for key in ("matter_id", "archive_number", "title", "aliases", "summary", "status", "created_from_binding_id", "binding_sha256"):
                if matter.get(key) != planned_matter.get(key):
                    raise RuntimeError("TOPOLOGY_COMMITTED_MATTER_PLAN_MISMATCH")
        actual_entities = {x.get("entity_id"): x for x in self._entities().get("entities", []) if isinstance(x, dict)}
        for planned_entity in row.get("planned_entities", {}).get("entities", []):
            if not isinstance(planned_entity, dict) or planned_entity.get("created_from_binding_id") != row["binding_id"]:
                continue
            actual = actual_entities.get(planned_entity.get("entity_id"))
            if not isinstance(actual, dict):
                raise RuntimeError("TOPOLOGY_COMMITTED_ENTITY_MISSING")
            for key in ("entity_id", "entity_type", "canonical_name", "aliases", "identity_notes", "created_from_binding_id"):
                if actual.get(key) != planned_entity.get(key):
                    raise RuntimeError("TOPOLOGY_COMMITTED_ENTITY_PLAN_MISMATCH")

    def finalize_binding_unlocked(self, binding_id: str, case: dict[str, Any]) -> dict[str, Any]:
        row = self._load_durable_intent(binding_id)
        tx_id = self._durable_tx_id(binding_id)
        if row.get("state") == "COMMITTED":
            self._durable.verify_committed(tx_id)
            self._verify_committed_effect(row, case)
            return row
        if self.archive._is_legacy_case(case):
            self._write_legacy_link(row)
        else:
            matter_id, proceeding_id = self._case_link(case)
            if matter_id != row["matter_id"] or proceeding_id != row["proceeding_id"]:
                raise RuntimeError("TOPOLOGY_CASE_FINALIZE_MISMATCH")
        self._verify_committed_effect(row, case)
        self._durable.commit(tx_id)
        row["state"] = "COMMITTED"
        row["committed_at"] = base.now_iso()
        row["updated_at"] = base.now_iso()
        self._store_transaction(row)
        return row
    def _recover_transactions(self) -> None:
        self._durable.recover()
        durable_binding_ids: set[str] = set()
        for tx_id in self._durable.transaction_ids():
            tx = self._durable.get_transaction(tx_id)
            request = tx.get("request") if isinstance(tx, dict) else None
            if not isinstance(request, dict) or request.get("application") != self.APPLICATION:
                continue
            binding_id = request.get("binding_id")
            if not isinstance(binding_id, str) or not binding_id:
                raise RuntimeError("TOPOLOGY_DURABLE_INTENT_BINDING_MISSING")
            durable_binding_ids.add(binding_id)
            row = self._load_durable_intent(binding_id)
            case_id = row.get("case_id")
            try:
                case = self.archive._load_case(case_id)
            except FileNotFoundError as exc:
                raise RuntimeError("TOPOLOGY_RECOVERY_CASE_MISSING") from exc
            if tx.get("state") == "COMMITTED":
                self._verify_committed_effect(row, case)
                row["state"] = "COMMITTED"
                self._store_transaction(row)
                continue
            self._persist_planned_topology(row, mark_state=False)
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
                case = self.archive._load_case(case_id)
            self._verify_committed_effect(row, case)
            self._durable.commit(tx_id)
            row["state"] = "COMMITTED"
            row["committed_at"] = base.now_iso()
            row["updated_at"] = base.now_iso()
            self._store_transaction(row)
        for projection in self._transactions().get("transactions", []):
            if not isinstance(projection, dict):
                raise RuntimeError("TOPOLOGY_TRANSACTION_PROJECTION_INVALID")
            binding_id = projection.get("binding_id")
            if binding_id not in durable_binding_ids:
                raise RuntimeError("TOPOLOGY_PROJECTION_WITHOUT_DURABLE_INTENT")

    def bind_case_unlocked(self, case: dict[str, Any], binding: dict[str, Any], binding_id: str | None = None,
                           current_document_id: str | None = None, current_document_sha: str | None = None,
                           dry_run: bool = False) -> dict[str, Any]:
        errors = validate_topology_binding(binding)
        if errors:
            raise ValueError("TOPOLOGY_BINDING_INVALID:" + "|".join(errors))
        bid = self._binding_id(case["case_id"], binding, binding_id)
        tx = self._transaction_for_binding(
            case, binding, bid, persist=False,
            current_document_id=current_document_id,
            current_document_sha=current_document_sha,
        )
        if tx.get("planned_matter"):
            self._validate_transaction_plan(tx)
            row = tx
            if tx.get("state") == "COMMITTED":
                self._durable.verify_committed(self._durable_tx_id(bid))
                self._verify_committed_effect(tx, case)
                return {
                    "binding_id": bid, "binding_sha256": row["binding_sha256"],
                    "matter_id": row["matter_id"], "matter_archive_number": row["matter_archive_number"],
                    "proceeding_id": row["proceeding_id"], "proceeding_archive_number": row["proceeding_archive_number"],
                }
        else:
            row = self._build_transaction_plan(case, binding, tx, current_document_id, current_document_sha)
        self._validate_persist_paths(row["planned_matter"])
        if dry_run:
            return {
                "binding_id": bid, "binding_sha256": row["binding_sha256"],
                "matter_id": row["matter_id"], "matter_archive_number": row["matter_archive_number"],
                "proceeding_id": row["proceeding_id"], "proceeding_archive_number": row["proceeding_archive_number"],
            }
        if not self._durable.transaction_exists(self._durable_tx_id(bid)):
            immutable = json.loads(json.dumps(row, ensure_ascii=False))
            immutable["state"] = "PENDING"
            row = self._ensure_durable_intent(immutable)
            row["state"] = "PENDING"
            self._store_transaction(row)
        else:
            row = self._load_durable_intent(
                bid, expected_binding_sha=row["binding_sha256"],
                current_document_id=current_document_id,
                current_document_sha=current_document_sha,
                enforce_document_context=True,
            )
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
