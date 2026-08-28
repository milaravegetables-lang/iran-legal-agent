# VALIDATION EVIDENCE — IRAN-LEGAL-SOURCE-HANDLE-EVIDENCE-001

Mode: Apply
Attempt: Original
Baseline: `bc9c5052e209124c127a462abcb0d64d230e741a`

## Implemented trust boundary
- ChatGPT/model input cannot select legal-source files by raw reference or path.
- Director builds a source-handle catalog only from the protected `source_packet` for selected coverage/workflows.
- Evidence operations accept Director-issued `source_handle_id`; raw `reference`, `path`, `source_reference`, `canonical_source_path`, and `absolute_path` are forbidden.
- Handle identity binds packet selection, canonical resolved source identity, source class, exact raw SHA-256, and byte length.
- Snapshot/span operations use exact raw bytes; currentness capability remains false for local Project Sources/Legal Core references.
## Executed checks
- Focused Source Handle suite: `22/22 PASS`.
- Full Director suite: `87/87 PASS`.
- Five consecutive full-suite replays: `RUN1..RUN5=PASS`.
- PowerShell runner E2E: `SOURCE_HANDLE_E2E_PASS=True`.
- Python compile: PASS.
- `git diff --check`: PASS.
- Protected Legal Core / registries / Project Sources / workflow binding: zero diff.
- Secret-pattern scan: `0` hits.
- Network/provider scan in changed runtime code: `0` hits.
- `gitleaks`: unavailable; no PASS claimed.

## Adversarial coverage
- forged handle: rejected;
- unknown handle: rejected;
- cross-packet handle replay: rejected;
- raw-reference/path injection: rejected;
- source tamper / forged span: rejected;
- local-currentness promotion: rejected.
## Evidence class / limits
- E2: deterministic/static and focused regression evidence.
- E3: actual PowerShell runner behavior.
- No E4 live official-law retrieval or legal-conclusion acceptance is claimed.
- This Stage does not make local Project Sources or Legal Core references authoritative current law.

Rollback: revert the Stage commit to exact baseline `bc9c5052e209124c127a462abcb0d64d230e741a`; no data/schema/deployment migration.
Review gate: one independent read-only review of the exact frozen candidate is required before PASS/freeze.
