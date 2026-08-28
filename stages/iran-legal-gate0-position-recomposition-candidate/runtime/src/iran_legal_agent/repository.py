"""Transactional, case-scoped SQLite repository with versioning and invalidation."""
from __future__ import annotations

import contextlib
import hashlib
import json
import shutil
import sqlite3
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

from .errors import ConflictError, ScopeDeniedError, ValidationError
from .models import CaseCreateRequest, CaseRecord, RecordEnvelope, RecordState, RecordType


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def pseudonym(value: str) -> str:
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


class CaseRepository:
    def __init__(self, database_path: Path, migration_root: Path) -> None:
        self.database_path = database_path.resolve()
        self.migration_root = migration_root.resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._write_lock = threading.RLock()
        self.migrate()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10, isolation_level=None, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = FULL")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    @contextlib.contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with self._write_lock:
            connection = self._connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                yield connection
                connection.execute("COMMIT")
            except Exception:
                with contextlib.suppress(sqlite3.Error):
                    connection.execute("ROLLBACK")
                raise
            finally:
                connection.close()

    def migrate(self) -> None:
        migrations = sorted(self.migration_root.glob("[0-9][0-9][0-9]_*.sql"))
        if not migrations:
            raise ValidationError("MIGRATION_MISSING", "no database migrations were found")
        with self._write_lock:
            connection = self._connect()
            try:
                for path in migrations:
                    version = int(path.name.split("_", 1)[0])
                    sql = path.read_text(encoding="utf-8")
                    digest = hashlib.sha256(sql.encode("utf-8")).hexdigest()
                    try:
                        existing = connection.execute(
                            "SELECT sha256 FROM schema_migrations WHERE version = ?", (version,)
                        ).fetchone()
                    except sqlite3.OperationalError:
                        existing = None
                    if existing:
                        if existing["sha256"] != digest:
                            raise ConflictError("MIGRATION_CHANGED", f"applied migration {version} changed")
                        continue
                    connection.executescript(sql)
                    connection.execute(
                        "INSERT INTO schema_migrations(version, name, sha256, applied_at) VALUES (?, ?, ?, ?)",
                        (version, path.name, digest, now_iso()),
                    )
            finally:
                connection.close()

    def _case_exists(self, connection: sqlite3.Connection, case_id: str) -> bool:
        return connection.execute("SELECT 1 FROM cases WHERE case_id = ?", (case_id,)).fetchone() is not None

    def create_case(self, request: CaseCreateRequest) -> CaseRecord:
        if request.idempotency_key:
            with contextlib.closing(self._connect()) as connection:
                existing = connection.execute(
                    "SELECT * FROM cases WHERE idempotency_key = ?", (request.idempotency_key,)
                ).fetchone()
                if existing:
                    return self._case_from_row(existing)
        case_id = "case_" + uuid.uuid4().hex
        created = now_iso()
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO cases(case_id, version, title, metadata_json, provenance_json, status, state, created_at, updated_at, idempotency_key) VALUES (?, 1, ?, ?, ?, 'OPEN', 'CURRENT', ?, ?, ?)",
                (
                    case_id,
                    request.title,
                    canonical_json(request.metadata),
                    canonical_json(request.provenance),
                    created,
                    created,
                    request.idempotency_key,
                ),
            )
            payload = {"title": request.title, "metadata": request.metadata}
            self._insert_record_row(
                connection,
                record_id=case_id,
                version=1,
                case_id=case_id,
                record_type=RecordType.CASE,
                state=RecordState.CURRENT,
                status="OPEN",
                payload=payload,
                provenance=request.provenance,
                dependency_hash=None,
                created_at=created,
            )
        return self.get_case(case_id)

    def _case_from_row(self, row: sqlite3.Row) -> CaseRecord:
        return CaseRecord(
            case_id=row["case_id"],
            version=row["version"],
            title=row["title"],
            metadata=json.loads(row["metadata_json"]),
            provenance=json.loads(row["provenance_json"]),
            status=row["status"],
            state=RecordState(row["state"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def get_case(self, case_id: str) -> CaseRecord:
        with contextlib.closing(self._connect()) as connection:
            row = connection.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
        if row is None:
            raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "case is unavailable in the requested scope")
        return self._case_from_row(row)

    def update_case_metadata(
        self,
        case_id: str,
        metadata_patch: dict[str, Any],
        provenance: dict[str, Any],
        expected_version: int | None = None,
    ) -> CaseRecord:
        with self._transaction() as connection:
            row = connection.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
            if row is None:
                raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "case is unavailable in the requested scope")
            if expected_version is not None and row["version"] != expected_version:
                raise ConflictError("VERSION_CONFLICT", "case version changed")
            metadata = json.loads(row["metadata_json"])
            metadata.update(metadata_patch)
            version = row["version"] + 1
            updated = now_iso()
            connection.execute(
                "UPDATE cases SET version = ?, metadata_json = ?, provenance_json = ?, updated_at = ? WHERE case_id = ?",
                (version, canonical_json(metadata), canonical_json(provenance), updated, case_id),
            )
            self._supersede_and_insert(
                connection,
                record_id=case_id,
                case_id=case_id,
                record_type=RecordType.CASE,
                state=RecordState.CURRENT,
                status=row["status"],
                payload={"title": row["title"], "metadata": metadata},
                provenance=provenance,
                dependency_hash=None,
            )
        return self.get_case(case_id)

    def _insert_record_row(
        self,
        connection: sqlite3.Connection,
        *,
        record_id: str,
        version: int,
        case_id: str,
        record_type: RecordType,
        state: RecordState,
        status: str,
        payload: dict[str, Any],
        provenance: dict[str, Any],
        dependency_hash: str | None,
        created_at: str | None = None,
    ) -> None:
        timestamp = created_at or now_iso()
        content_hash = sha_json(
            {
                "record_id": record_id,
                "version": version,
                "case_id": case_id,
                "record_type": record_type.value,
                "state": state.value,
                "status": status,
                "payload": payload,
                "provenance": provenance,
                "dependency_hash": dependency_hash,
            }
        )
        connection.execute(
            "INSERT INTO records(record_id, version, case_id, record_type, state, status, payload_json, provenance_json, dependency_hash, content_hash, is_current, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)",
            (
                record_id,
                version,
                case_id,
                record_type.value,
                state.value,
                status,
                canonical_json(payload),
                canonical_json(provenance),
                dependency_hash,
                content_hash,
                timestamp,
                timestamp,
            ),
        )

    def _current_row(self, connection: sqlite3.Connection, case_id: str, record_id: str) -> sqlite3.Row:
        row = connection.execute(
            "SELECT * FROM records WHERE case_id = ? AND record_id = ? AND is_current = 1",
            (case_id, record_id),
        ).fetchone()
        if row is None:
            raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "record is unavailable in the requested scope")
        return row

    def _dependency_hash(self, connection: sqlite3.Connection, case_id: str, parent_ids: list[str]) -> str | None:
        if not parent_ids:
            return None
        parts: list[dict[str, Any]] = []
        for parent_id in sorted(set(parent_ids)):
            row = self._current_row(connection, case_id, parent_id)
            parts.append({"record_id": parent_id, "version": row["version"], "content_hash": row["content_hash"], "state": row["state"]})
        return sha_json(parts)

    def create_record(
        self,
        case_id: str,
        record_type: RecordType,
        payload: dict[str, Any],
        provenance: dict[str, Any],
        *,
        status: str = "ACTIVE",
        state: RecordState = RecordState.CURRENT,
        record_id: str | None = None,
        dependencies: list[tuple[str, str]] | None = None,
    ) -> RecordEnvelope:
        identifier = record_id or f"{record_type.value.lower()}_{uuid.uuid4().hex}"
        dependency_edges = dependencies or []
        with self._transaction() as connection:
            if not self._case_exists(connection, case_id):
                raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "case is unavailable in the requested scope")
            if connection.execute("SELECT 1 FROM records WHERE record_id = ?", (identifier,)).fetchone():
                raise ConflictError("RECORD_EXISTS", "record identifier already exists")
            parent_ids = [parent for parent, _ in dependency_edges]
            dep_hash = self._dependency_hash(connection, case_id, parent_ids)
            self._insert_record_row(
                connection,
                record_id=identifier,
                version=1,
                case_id=case_id,
                record_type=record_type,
                state=state,
                status=status,
                payload=payload,
                provenance=provenance,
                dependency_hash=dep_hash,
            )
            for parent_id, relation in dependency_edges:
                self._add_dependency(connection, case_id, parent_id, identifier, relation)
        return self.get_record(case_id, identifier)

    def create_record_batch(self, case_id: str, definitions: list[dict[str, Any]]) -> list[RecordEnvelope]:
        """Atomically create an ordered set of related records."""
        if not definitions or len(definitions) > 100:
            raise ValidationError("RECORD_BATCH_INVALID", "record batch must contain between 1 and 100 items")
        identifiers: list[str] = []
        with self._transaction() as connection:
            if not self._case_exists(connection, case_id):
                raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "case is unavailable in the requested scope")
            for index, item in enumerate(definitions):
                identifier = item.get("record_id") or f"{RecordType(item['record_type']).value.lower()}_{uuid.uuid4().hex}"
                if identifier in identifiers or connection.execute("SELECT 1 FROM records WHERE record_id = ?", (identifier,)).fetchone():
                    raise ConflictError("RECORD_EXISTS", f"record batch identifier already exists at item {index}")
                record_type = item["record_type"] if isinstance(item["record_type"], RecordType) else RecordType(item["record_type"])
                state_raw = item.get("state", RecordState.CURRENT)
                state = state_raw if isinstance(state_raw, RecordState) else RecordState(state_raw)
                dependencies = item.get("dependencies", [])
                parent_ids = [parent for parent, _ in dependencies]
                dependency_hash = self._dependency_hash(connection, case_id, parent_ids)
                self._insert_record_row(
                    connection,
                    record_id=identifier,
                    version=1,
                    case_id=case_id,
                    record_type=record_type,
                    state=state,
                    status=str(item.get("status", "ACTIVE")),
                    payload=dict(item.get("payload", {})),
                    provenance=dict(item.get("provenance", {})),
                    dependency_hash=dependency_hash,
                )
                identifiers.append(identifier)
                for parent_id, relation in dependencies:
                    self._add_dependency(connection, case_id, parent_id, identifier, relation)
        return [self.get_record(case_id, identifier) for identifier in identifiers]

    def create_source_watch_atomic(
        self,
        case_id: str,
        snapshot_id: str,
        payload: dict[str, Any],
        provenance: dict[str, Any],
        *,
        status: str,
        state: RecordState,
        dependent_ids: list[str],
    ) -> tuple[RecordEnvelope, bool, list[str]]:
        """Create or idempotently reuse one watch and bind its artifacts atomically."""
        if len(dependent_ids) > 1_000:
            raise ValidationError("DEPENDENCY_TRAVERSAL_LIMIT", "dependency traversal exceeded its configured safety bound")
        identity_hash = payload.get("watch_identity_sha256")
        if not isinstance(identity_hash, str) or len(identity_hash) != 64:
            raise ValidationError("SOURCE_WATCH_INVALID", "source watch identity hash is invalid")
        watch_id = "source_watch_" + uuid.uuid4().hex
        created = True
        invalidated: list[str] = []
        try:
            with self._transaction() as connection:
                if not self._case_exists(connection, case_id):
                    raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "case is unavailable in the requested scope")
                self._current_row(connection, case_id, snapshot_id)
                rows = connection.execute(
                    "SELECT * FROM records WHERE case_id = ? AND record_type = ? AND is_current = 1 ORDER BY record_id",
                    (case_id, RecordType.SOURCE_WATCH.value),
                ).fetchall()
                existing = next(
                    (
                        row
                        for row in rows
                        if json.loads(row["payload_json"]).get("watch_identity_sha256") == identity_hash
                    ),
                    None,
                )
                if existing is not None:
                    created = False
                    watch_id = existing["record_id"]
                    existing_payload = json.loads(existing["payload_json"])
                    if existing_payload.get("baseline_snapshot_id") != snapshot_id:
                        raise ConflictError(
                            "SOURCE_WATCH_REKEY_REQUIRED",
                            "the active document watch must be observed or explicitly rekeyed rather than re-registered",
                        )
                    for dependent_id in sorted(set(dependent_ids)):
                        if dependent_id != watch_id:
                            self._add_dependency(
                                connection,
                                case_id,
                                watch_id,
                                dependent_id,
                                "SOURCE_WATCH->DEPENDENT_ARTIFACT",
                            )
                    binding_count = int(
                        connection.execute(
                            "SELECT COUNT(DISTINCT child_id) AS count FROM dependencies WHERE case_id = ? AND parent_id = ? AND relation = ?",
                            (case_id, watch_id, "SOURCE_WATCH->DEPENDENT_ARTIFACT"),
                        ).fetchone()["count"]
                    )
                    if existing_payload.get("dependent_binding_count") != binding_count:
                        existing_payload["dependent_binding_count"] = binding_count
                        parents = [
                            row["parent_id"]
                            for row in connection.execute(
                                "SELECT parent_id FROM dependencies WHERE case_id = ? AND child_id = ?",
                                (case_id, watch_id),
                            )
                        ]
                        self._supersede_and_insert(
                            connection,
                            record_id=watch_id,
                            case_id=case_id,
                            record_type=RecordType.SOURCE_WATCH,
                            state=RecordState(existing["state"]),
                            status=existing["status"],
                            payload=existing_payload,
                            provenance=provenance,
                            dependency_hash=self._dependency_hash(connection, case_id, parents),
                        )
                    current_state = RecordState(existing["state"])
                    if current_state is not RecordState.CURRENT:
                        invalidated.extend(
                            self._invalidate_descendants(
                                connection,
                                case_id,
                                watch_id,
                                f"source watch {watch_id} is not current",
                            )
                        )
                else:
                    normalized_payload = dict(payload)
                    normalized_payload["dependent_binding_count"] = len(set(dependent_ids))
                    dependency_hash = self._dependency_hash(connection, case_id, [snapshot_id])
                    self._insert_record_row(
                        connection,
                        record_id=watch_id,
                        version=1,
                        case_id=case_id,
                        record_type=RecordType.SOURCE_WATCH,
                        state=state,
                        status=status,
                        payload=normalized_payload,
                        provenance=provenance,
                        dependency_hash=dependency_hash,
                    )
                    self._add_dependency(
                        connection,
                        case_id,
                        snapshot_id,
                        watch_id,
                        "SOURCE_SNAPSHOT->SOURCE_WATCH",
                    )
                    for dependent_id in sorted(set(dependent_ids)):
                        if dependent_id != watch_id:
                            self._add_dependency(
                                connection,
                                case_id,
                                watch_id,
                                dependent_id,
                                "SOURCE_WATCH->DEPENDENT_ARTIFACT",
                            )
                    if state is not RecordState.CURRENT:
                        invalidated.extend(
                            self._invalidate_descendants(
                                connection,
                                case_id,
                                watch_id,
                                f"source watch {watch_id} is not current",
                            )
                        )
        except sqlite3.IntegrityError as exc:
            raise ConflictError("SOURCE_WATCH_CONFLICT", "a concurrent active watch already owns this identity") from exc
        return self.get_record(case_id, watch_id), created, sorted(set(invalidated))

    def apply_source_observation_atomic(
        self,
        case_id: str,
        watch_id: str,
        expected_version: int,
        candidate_snapshot_id: str,
        dependent_ids: list[str],
        watch_payload: dict[str, Any],
        *,
        watch_status: str,
        watch_state: RecordState,
        invalidate_dependents: bool,
        change_payload: dict[str, Any],
        change_status: str,
        change_state: RecordState,
        provenance: dict[str, Any],
    ) -> tuple[RecordEnvelope, RecordEnvelope, list[str]]:
        """Commit observation bindings, watch state, invalidation, and change record together."""
        if len(dependent_ids) > 1_000:
            raise ValidationError("DEPENDENCY_TRAVERSAL_LIMIT", "dependency traversal exceeded its configured safety bound")
        change_id = "source_change_" + uuid.uuid4().hex
        invalidated: list[str] = []
        with self._transaction() as connection:
            if not self._case_exists(connection, case_id):
                raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "case is unavailable in the requested scope")
            current = self._current_row(connection, case_id, watch_id)
            if current["record_type"] != RecordType.SOURCE_WATCH.value:
                raise ValidationError("SOURCE_WATCH_INVALID", "observation target is not a source watch")
            if current["version"] != expected_version:
                raise ConflictError("VERSION_CONFLICT", "source watch changed during observation")
            baseline_snapshot_id = change_payload.get("old_snapshot_id")
            if not isinstance(baseline_snapshot_id, str):
                raise ValidationError("SOURCE_CHANGE_INVALID", "source change lacks its baseline snapshot")
            self._current_row(connection, case_id, baseline_snapshot_id)
            self._current_row(connection, case_id, candidate_snapshot_id)
            self._add_dependency(
                connection,
                case_id,
                candidate_snapshot_id,
                watch_id,
                "OBSERVED_SNAPSHOT->SOURCE_WATCH",
            )
            for dependent_id in sorted(set(dependent_ids)):
                if dependent_id != watch_id:
                    self._add_dependency(
                        connection,
                        case_id,
                        watch_id,
                        dependent_id,
                        "SOURCE_WATCH->DEPENDENT_ARTIFACT",
                    )
            binding_count = int(
                connection.execute(
                    "SELECT COUNT(DISTINCT child_id) AS count FROM dependencies WHERE case_id = ? AND parent_id = ? AND relation = ?",
                    (case_id, watch_id, "SOURCE_WATCH->DEPENDENT_ARTIFACT"),
                ).fetchone()["count"]
            )
            normalized_watch_payload = dict(watch_payload)
            normalized_watch_payload["dependent_binding_count"] = binding_count
            parents = [
                row["parent_id"]
                for row in connection.execute(
                    "SELECT parent_id FROM dependencies WHERE case_id = ? AND child_id = ?",
                    (case_id, watch_id),
                )
            ]
            self._supersede_and_insert(
                connection,
                record_id=watch_id,
                case_id=case_id,
                record_type=RecordType.SOURCE_WATCH,
                state=watch_state,
                status=watch_status,
                payload=normalized_watch_payload,
                provenance=provenance,
                dependency_hash=self._dependency_hash(connection, case_id, parents),
            )
            if invalidate_dependents:
                invalidated.extend(
                    self._invalidate_descendants(
                        connection,
                        case_id,
                        watch_id,
                        f"upstream source watch {watch_id} changed",
                    )
                )
            normalized_change_payload = dict(change_payload)
            normalized_change_payload["invalidated_record_ids"] = sorted(set(invalidated))
            change_dependencies = [watch_id, baseline_snapshot_id, candidate_snapshot_id]
            self._insert_record_row(
                connection,
                record_id=change_id,
                version=1,
                case_id=case_id,
                record_type=RecordType.SOURCE_CHANGE,
                state=change_state,
                status=change_status,
                payload=normalized_change_payload,
                provenance=provenance,
                dependency_hash=self._dependency_hash(connection, case_id, change_dependencies),
            )
            self._add_dependency(connection, case_id, watch_id, change_id, "SOURCE_WATCH->SOURCE_CHANGE")
            self._add_dependency(connection, case_id, baseline_snapshot_id, change_id, "OLD_SNAPSHOT->SOURCE_CHANGE")
            self._add_dependency(connection, case_id, candidate_snapshot_id, change_id, "NEW_SNAPSHOT->SOURCE_CHANGE")
        return (
            self.get_record(case_id, watch_id),
            self.get_record(case_id, change_id),
            sorted(set(invalidated)),
        )

    def _supersede_and_insert(
        self,
        connection: sqlite3.Connection,
        *,
        record_id: str,
        case_id: str,
        record_type: RecordType,
        state: RecordState,
        status: str,
        payload: dict[str, Any],
        provenance: dict[str, Any],
        dependency_hash: str | None,
    ) -> int:
        current = self._current_row(connection, case_id, record_id)
        next_version = current["version"] + 1
        connection.execute(
            "UPDATE records SET is_current = 0, state = 'SUPERSEDED', updated_at = ? WHERE record_id = ? AND version = ?",
            (now_iso(), record_id, current["version"]),
        )
        self._insert_record_row(
            connection,
            record_id=record_id,
            version=next_version,
            case_id=case_id,
            record_type=record_type,
            state=state,
            status=status,
            payload=payload,
            provenance=provenance,
            dependency_hash=dependency_hash,
        )
        return next_version

    def update_record(
        self,
        case_id: str,
        record_id: str,
        payload: dict[str, Any],
        provenance: dict[str, Any],
        *,
        status: str | None = None,
        state: RecordState = RecordState.CURRENT,
        expected_version: int | None = None,
        invalidate_dependents: bool = True,
    ) -> RecordEnvelope:
        with self._transaction() as connection:
            current = self._current_row(connection, case_id, record_id)
            if expected_version is not None and current["version"] != expected_version:
                raise ConflictError("VERSION_CONFLICT", "record version changed")
            parents = [row["parent_id"] for row in connection.execute(
                "SELECT parent_id FROM dependencies WHERE case_id = ? AND child_id = ?", (case_id, record_id)
            )]
            dep_hash = self._dependency_hash(connection, case_id, parents)
            self._supersede_and_insert(
                connection,
                record_id=record_id,
                case_id=case_id,
                record_type=RecordType(current["record_type"]),
                state=state,
                status=status or current["status"],
                payload=payload,
                provenance=provenance,
                dependency_hash=dep_hash,
            )
            if invalidate_dependents:
                self._invalidate_descendants(connection, case_id, record_id, f"upstream {record_id} changed")
        return self.get_record(case_id, record_id)

    def _add_dependency(self, connection: sqlite3.Connection, case_id: str, parent_id: str, child_id: str, relation: str) -> None:
        self._current_row(connection, case_id, parent_id)
        self._current_row(connection, case_id, child_id)
        if parent_id == child_id:
            raise ValidationError("DEPENDENCY_CYCLE", "self dependency is forbidden")
        visited: set[str] = set()
        frontier = [child_id]
        while frontier:
            node = frontier.pop()
            if node == parent_id:
                raise ValidationError("DEPENDENCY_CYCLE", "dependency would create a cycle")
            if node in visited:
                continue
            visited.add(node)
            frontier.extend(
                row["child_id"]
                for row in connection.execute(
                    "SELECT child_id FROM dependencies WHERE case_id = ? AND parent_id = ?", (case_id, node)
                )
            )
        connection.execute(
            "INSERT OR IGNORE INTO dependencies(case_id, parent_id, child_id, relation, created_at) VALUES (?, ?, ?, ?, ?)",
            (case_id, parent_id, child_id, relation, now_iso()),
        )

    def add_dependency(self, case_id: str, parent_id: str, child_id: str, relation: str) -> None:
        with self._transaction() as connection:
            self._add_dependency(connection, case_id, parent_id, child_id, relation)

    def _invalidate_descendants(self, connection: sqlite3.Connection, case_id: str, parent_id: str, reason: str) -> list[str]:
        queue = [parent_id]
        visited = {parent_id}
        invalidated: list[str] = []
        while queue:
            node = queue.pop(0)
            children = [row["child_id"] for row in connection.execute(
                "SELECT child_id FROM dependencies WHERE case_id = ? AND parent_id = ?", (case_id, node)
            )]
            for child_id in children:
                if child_id in visited:
                    continue
                visited.add(child_id)
                queue.append(child_id)
                current = self._current_row(connection, case_id, child_id)
                if current["state"] in {RecordState.STALE.value, RecordState.INVALID.value}:
                    continue
                payload = json.loads(current["payload_json"])
                payload["invalidation"] = {"reason": reason, "at": now_iso(), "upstream_id": parent_id}
                self._supersede_and_insert(
                    connection,
                    record_id=child_id,
                    case_id=case_id,
                    record_type=RecordType(current["record_type"]),
                    state=RecordState.STALE,
                    status=current["status"],
                    payload=payload,
                    provenance={"source": "dependency-invalidation", "upstream_id": parent_id},
                    dependency_hash=current["dependency_hash"],
                )
                invalidated.append(child_id)
        return invalidated

    def invalidate_descendants(self, case_id: str, parent_id: str, reason: str) -> list[str]:
        with self._transaction() as connection:
            self._current_row(connection, case_id, parent_id)
            return self._invalidate_descendants(connection, case_id, parent_id, reason)

    def expire_source_watches_atomic(
        self,
        case_id: str,
        due_watches: list[tuple[str, int, str]],
        occurred_at: str,
    ) -> dict[str, list[str]]:
        """Persist TTL expiry and descendant invalidation in one transaction.

        The freshness layer selects due rows using trusted server time.  This
        method rechecks the exact version and due value under the write lock so
        a concurrent observation cannot be expired from a stale read.
        """
        if len(due_watches) > 1_000:
            raise ValidationError("SOURCE_WATCH_LIMIT", "source watch expiration exceeds its safety bound")
        expired: list[str] = []
        invalidated: list[str] = []
        with self._transaction() as connection:
            if not self._case_exists(connection, case_id):
                raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "case is unavailable in the requested scope")
            for watch_id, expected_version, expected_due_at in sorted(due_watches):
                current = self._current_row(connection, case_id, watch_id)
                if current["record_type"] != RecordType.SOURCE_WATCH.value:
                    raise ValidationError("SOURCE_WATCH_INVALID", "expiration target is not a source watch")
                if current["version"] != expected_version:
                    raise ConflictError("VERSION_CONFLICT", "source watch changed during expiration reconciliation")
                payload = json.loads(current["payload_json"])
                if payload.get("next_check_due_at") != expected_due_at:
                    raise ConflictError("VERSION_CONFLICT", "source watch due time changed during reconciliation")
                if current["state"] != RecordState.CURRENT.value or current["status"] != "CURRENT_WITHIN_WINDOW":
                    continue
                if expected_due_at >= occurred_at:
                    continue
                payload.update(
                    {
                        "freshness_state": "DUE_FOR_CHECK",
                        "expired_at": occurred_at,
                        "expiration_reason": "trusted server time exceeded next_check_due_at",
                    }
                )
                parents = [
                    row["parent_id"]
                    for row in connection.execute(
                        "SELECT parent_id FROM dependencies WHERE case_id = ? AND child_id = ?",
                        (case_id, watch_id),
                    )
                ]
                dependency_hash = self._dependency_hash(connection, case_id, parents)
                self._supersede_and_insert(
                    connection,
                    record_id=watch_id,
                    case_id=case_id,
                    record_type=RecordType.SOURCE_WATCH,
                    state=RecordState.PENDING,
                    status="DUE_FOR_CHECK",
                    payload=payload,
                    provenance={"source": "trusted-freshness-expiry", "occurred_at": occurred_at},
                    dependency_hash=dependency_hash,
                )
                expired.append(watch_id)
                invalidated.extend(
                    self._invalidate_descendants(
                        connection,
                        case_id,
                        watch_id,
                        f"source watch {watch_id} expired at {occurred_at}",
                    )
                )
        return {
            "expired_watch_ids": sorted(set(expired)),
            "invalidated_record_ids": sorted(set(invalidated)),
        }

    def _record_from_row(self, row: sqlite3.Row) -> RecordEnvelope:
        return RecordEnvelope(
            record_id=row["record_id"],
            case_id=row["case_id"],
            record_type=RecordType(row["record_type"]),
            version=row["version"],
            state=RecordState(row["state"]),
            status=row["status"],
            payload=json.loads(row["payload_json"]),
            provenance=json.loads(row["provenance_json"]),
            dependency_hash=row["dependency_hash"],
            content_hash=row["content_hash"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def get_record(self, case_id: str, record_id: str, version: int | None = None) -> RecordEnvelope:
        query = "SELECT * FROM records WHERE case_id = ? AND record_id = ?"
        parameters: tuple[Any, ...] = (case_id, record_id)
        if version is None:
            query += " AND is_current = 1"
        else:
            query += " AND version = ?"
            parameters += (version,)
        with contextlib.closing(self._connect()) as connection:
            row = connection.execute(query, parameters).fetchone()
        if row is None:
            raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "record is unavailable in the requested scope")
        return self._record_from_row(row)

    def list_records(
        self,
        case_id: str,
        record_type: RecordType | None = None,
        *,
        current_only: bool = True,
        include_stale: bool = True,
        limit: int = 200,
    ) -> list[RecordEnvelope]:
        self.get_case(case_id)
        clauses = ["case_id = ?"]
        parameters: list[Any] = [case_id]
        if record_type:
            clauses.append("record_type = ?")
            parameters.append(record_type.value)
        if current_only:
            clauses.append("is_current = 1")
        if not include_stale:
            clauses.append("state <> 'STALE'")
        query = f"SELECT * FROM records WHERE {' AND '.join(clauses)} ORDER BY updated_at, record_id LIMIT ?"
        parameters.append(max(1, min(limit, 1000)))
        with contextlib.closing(self._connect()) as connection:
            rows = connection.execute(query, tuple(parameters)).fetchall()
        return [self._record_from_row(row) for row in rows]

    def list_dependencies(self, case_id: str) -> list[dict[str, Any]]:
        self.get_case(case_id)
        with contextlib.closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT d.parent_id, d.child_id, d.relation,
                       p.record_type AS parent_type, p.state AS parent_state,
                       c.record_type AS child_type, c.state AS child_state
                FROM dependencies d
                JOIN records p ON p.record_id = d.parent_id AND p.case_id = d.case_id AND p.is_current = 1
                JOIN records c ON c.record_id = d.child_id AND c.case_id = d.case_id AND c.is_current = 1
                WHERE d.case_id = ?
                ORDER BY d.parent_id, d.child_id, d.relation
                """,
                (case_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def descendant_ids(self, case_id: str, parent_id: str, *, limit: int = 512) -> list[str]:
        """Return bounded current descendants without exposing another case.

        Source-freshness invalidation needs to bind a watch to every existing
        case artifact that already descends from a snapshot.  The graph is
        case-scoped and acyclic at write time; this read remains bounded so a
        malformed or unexpectedly broad case cannot turn a freshness check
        into an unbounded traversal.
        """
        maximum = max(1, min(limit, 1_000))
        with contextlib.closing(self._connect()) as connection:
            self._current_row(connection, case_id, parent_id)
            queue = [parent_id]
            visited = {parent_id}
            descendants: list[str] = []
            while queue:
                node = queue.pop(0)
                children = [
                    row["child_id"]
                    for row in connection.execute(
                        "SELECT child_id FROM dependencies WHERE case_id = ? AND parent_id = ? ORDER BY child_id",
                        (case_id, node),
                    )
                ]
                for child_id in children:
                    if child_id in visited:
                        continue
                    visited.add(child_id)
                    descendants.append(child_id)
                    if len(descendants) > maximum:
                        raise ValidationError("DEPENDENCY_TRAVERSAL_LIMIT", "dependency traversal exceeded its safety bound")
                    queue.append(child_id)
        return descendants

    def planner_state_version(self, case_id: str) -> int:
        """Return a monotonic case-local state token for optimistic planner checks.

        A new current record version is inserted for every protected state
        mutation. SQLite's rowid therefore gives a stable integer snapshot token
        without exposing database internals to the model. Audit-only events do
        not advance it, so tracing cannot falsely stale a valid proposal.
        """
        self.get_case(case_id)
        with contextlib.closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(rowid), 0) AS state_version FROM records WHERE case_id = ? AND is_current = 1",
                (case_id,),
            ).fetchone()
        value = int(row["state_version"]) if row is not None else 0
        if value < 1:
            raise ValidationError("CASE_STATE_INVALID", "case has no current state record")
        return value

    def create_run(self, case_id: str, task_hash: str, budgets: dict[str, Any]) -> str:
        self.get_case(case_id)
        run_id = "run_" + uuid.uuid4().hex
        created = now_iso()
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO runs(run_id, case_id, status, task_hash, result_json, budgets_json, created_at, updated_at) VALUES (?, ?, 'RUNNING', ?, '{}', ?, ?, ?)",
                (run_id, case_id, task_hash, canonical_json(budgets), created, created),
            )
        return run_id

    def update_run(self, run_id: str, case_id: str, status: str, result: dict[str, Any]) -> None:
        with self._transaction() as connection:
            cursor = connection.execute(
                "UPDATE runs SET status = ?, result_json = ?, updated_at = ? WHERE run_id = ? AND case_id = ?",
                (status, canonical_json(result), now_iso(), run_id, case_id),
            )
            if cursor.rowcount != 1:
                raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "run is unavailable in the requested scope")

    def get_run(self, run_id: str, case_id: str) -> dict[str, Any]:
        query = "SELECT * FROM runs WHERE run_id = ? AND case_id = ?"
        parameters: tuple[Any, ...] = (run_id, case_id)
        with contextlib.closing(self._connect()) as connection:
            row = connection.execute(query, parameters).fetchone()
        if row is None:
            raise ScopeDeniedError("SCOPE_DENIED_OR_NOT_FOUND", "run is unavailable in the requested scope")
        return {
            "run_id": row["run_id"],
            "case_id": row["case_id"],
            "status": row["status"],
            "task_hash": row["task_hash"],
            "result": json.loads(row["result_json"]),
            "budgets": json.loads(row["budgets_json"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def record_audit(
        self,
        *,
        case_id: str | None,
        run_id: str | None,
        actor_class: str,
        event_type: str,
        subject_id: str | None,
        details: dict[str, Any],
    ) -> str:
        event_id = "audit_" + uuid.uuid4().hex
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO audit_events(event_id, occurred_at, case_id_hash, run_id, actor_class, event_type, subject_id, details_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    event_id,
                    now_iso(),
                    pseudonym(case_id) if case_id else None,
                    run_id,
                    actor_class,
                    event_type,
                    subject_id,
                    canonical_json(details),
                ),
            )
        return event_id

    def list_audit(self, run_id: str, case_id: str, limit: int = 500) -> list[dict[str, Any]]:
        with contextlib.closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT * FROM audit_events WHERE run_id = ? AND case_id_hash = ? ORDER BY sequence LIMIT ?",
                (run_id, pseudonym(case_id), min(max(limit, 1), 1000)),
            ).fetchall()
        return [
            {
                "sequence": row["sequence"],
                "event_id": row["event_id"],
                "occurred_at": row["occurred_at"],
                "case_id_hash": row["case_id_hash"],
                "run_id": row["run_id"],
                "actor_class": row["actor_class"],
                "event_type": row["event_type"],
                "subject_id": row["subject_id"],
                "details": json.loads(row["details_json"]),
            }
            for row in rows
        ]

    def get_idempotent(self, scope: str, key: str, request_hash: str) -> dict[str, Any] | None:
        with contextlib.closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT request_hash, response_json FROM idempotency WHERE scope = ? AND idempotency_key = ?",
                (scope, key),
            ).fetchone()
        if row is None:
            return None
        if row["request_hash"] != request_hash:
            raise ConflictError("IDEMPOTENCY_MISMATCH", "idempotency key was reused with different input")
        return json.loads(row["response_json"])

    def put_idempotent(self, scope: str, key: str, request_hash: str, response: dict[str, Any]) -> None:
        with self._transaction() as connection:
            try:
                connection.execute(
                    "INSERT INTO idempotency(scope, idempotency_key, request_hash, response_json, created_at) VALUES (?, ?, ?, ?, ?)",
                    (scope, key, request_hash, canonical_json(response), now_iso()),
                )
            except sqlite3.IntegrityError:
                existing = connection.execute(
                    "SELECT request_hash FROM idempotency WHERE scope = ? AND idempotency_key = ?", (scope, key)
                ).fetchone()
                if existing is None or existing["request_hash"] != request_hash:
                    raise ConflictError("IDEMPOTENCY_MISMATCH", "idempotency key was reused with different input")

    def backup(self, destination: Path) -> Path:
        target = destination.resolve()
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if target == self.database_path or target.is_dir():
            raise ValidationError("BACKUP_PATH_INVALID", "backup destination must be a separate file")
        source = self._connect()
        backup = sqlite3.connect(target)
        try:
            source.backup(backup)
        finally:
            backup.close()
            source.close()
        return target

    def integrity_check(self) -> dict[str, Any]:
        with contextlib.closing(self._connect()) as connection:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
            foreign = connection.execute("PRAGMA foreign_key_check").fetchall()
            migrations = connection.execute("SELECT version, name, sha256, applied_at FROM schema_migrations ORDER BY version").fetchall()
        return {
            "integrity_check": integrity,
            "foreign_key_violations": len(foreign),
            "migrations": [dict(row) for row in migrations],
        }
