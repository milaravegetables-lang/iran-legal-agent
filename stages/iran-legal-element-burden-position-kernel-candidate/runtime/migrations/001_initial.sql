PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cases (
    case_id TEXT PRIMARY KEY,
    version INTEGER NOT NULL CHECK (version >= 1),
    title TEXT,
    metadata_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    status TEXT NOT NULL,
    state TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    idempotency_key TEXT UNIQUE
);

CREATE TABLE IF NOT EXISTS records (
    record_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version >= 1),
    case_id TEXT NOT NULL REFERENCES cases(case_id) ON DELETE RESTRICT,
    record_type TEXT NOT NULL,
    state TEXT NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    dependency_hash TEXT,
    content_hash TEXT NOT NULL,
    is_current INTEGER NOT NULL CHECK (is_current IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (record_id, version)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_records_one_current
ON records(record_id) WHERE is_current = 1;

CREATE INDEX IF NOT EXISTS idx_records_case_type_current
ON records(case_id, record_type, is_current, updated_at);

CREATE TABLE IF NOT EXISTS dependencies (
    case_id TEXT NOT NULL REFERENCES cases(case_id) ON DELETE RESTRICT,
    parent_id TEXT NOT NULL,
    child_id TEXT NOT NULL,
    relation TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (case_id, parent_id, child_id, relation),
    CHECK (parent_id <> child_id)
);

CREATE INDEX IF NOT EXISTS idx_dependencies_parent ON dependencies(case_id, parent_id);
CREATE INDEX IF NOT EXISTS idx_dependencies_child ON dependencies(case_id, child_id);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id) ON DELETE RESTRICT,
    status TEXT NOT NULL,
    task_hash TEXT NOT NULL,
    result_json TEXT NOT NULL,
    budgets_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_runs_case_created ON runs(case_id, created_at);

CREATE TABLE IF NOT EXISTS audit_events (
    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    occurred_at TEXT NOT NULL,
    case_id_hash TEXT,
    run_id TEXT,
    actor_class TEXT NOT NULL,
    event_type TEXT NOT NULL,
    subject_id TEXT,
    details_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_run ON audit_events(run_id, sequence);

CREATE TABLE IF NOT EXISTS idempotency (
    scope TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (scope, idempotency_key)
);
