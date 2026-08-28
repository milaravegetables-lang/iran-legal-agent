CREATE UNIQUE INDEX IF NOT EXISTS idx_source_watch_identity_current
ON records(case_id, json_extract(payload_json, '$.watch_identity_sha256'))
WHERE is_current = 1
  AND record_type = 'SOURCE_WATCH'
  AND json_extract(payload_json, '$.watch_identity_sha256') IS NOT NULL;

