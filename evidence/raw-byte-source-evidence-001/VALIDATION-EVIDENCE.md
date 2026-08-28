# VALIDATION EVIDENCE — IRAN-LEGAL-RAW-BYTE-SOURCE-EVIDENCE-001

Mode: Apply
Attempt: Original
Baseline: `bc9c5052e209124c127a462abcb0d64d230e741a`

## Implemented boundary
- New standalone `source_evidence.py`; no reuse or patch of exhausted Semantic Graph family.
- Trusted source resolution is confined to Project Sources and protected Legal Core roots.
- Source identity uses exact raw bytes, SHA-256 and byte length.
- Strict UTF-8 decoding preserves CRLF/LF and BOM bytes; NUL-bearing binary-like text is fail-closed.
- Director-issued span tokens bind reference, source class, source snapshot, raw byte start/end and raw span SHA-256.
- Duplicate/overlapping occurrences are returned explicitly; no first-match guessing.
- Span verification rejects stale source bytes, forged IDs, class/currentness promotion and cross-source replay.

## Deterministic tests
- Focused source-evidence suite: `15/15 PASS`.
- Full Director test directory: `80/80 PASS`.
- Five consecutive full-suite replays: `RUN1..RUN5=PASS`.
- Prior accepted Director regression subset: `49/49 PASS`.

## Behavioral runner evidence
Executed through `integration/chatgpt-director/run-director.ps1` using UTF-8 JSON input:
- source snapshot: PASS
- source find: PASS
- source span verify: PASS
- forged span ID: REJECTED
- cross-source replay: REJECTED
- currentness capability promotion: REJECTED
Marker: `RAW_BYTE_SOURCE_E2E_PASS=True`.

## Integrity / security
- Python compile: PASS for Director, source-evidence module and focused tests.
- `git diff --check`: PASS.
- Protected `stages/**`, `workspace/project-sources/**` and workflow binding: zero diff.
- Secret-pattern scan: 0 hits.
- Unexpected control-character scan: 0 hits.
- New network/provider dependency scan in changed runtime code: 0 hits.
- `gitleaks`: unavailable; no PASS is claimed for it.

## Evidence class and limits
- E2: deterministic static/focused and regression evidence.
- E3: actual PowerShell runner behavior for positive and adversarial source-span flows.
- No E4 live official-law retrieval or legal-conclusion acceptance is claimed.
- `supports_verified_current` is deliberately false for both local Project Sources and Legal Core references.

## Rollback
Revert the Stage commit to exact baseline `bc9c5052e209124c127a462abcb0d64d230e741a`.
No schema, archive, case-data, network, model-provider or deployment migration is involved.

## Review gate
Pending one independent read-only review of the exact frozen commit. A material FAIL permits only the Stage family's one Corrective Successor.
