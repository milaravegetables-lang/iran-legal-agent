# Validation Evidence — INTELLIGENT-CASE-INGEST-001

Baseline: `bb3e7b49912bbd6bb7e3081bcc5bdfac5d1df9e7`
Attempt: Original

## Implemented behavior
- Active INBOX excludes control, PROCESSED and UNRESOLVED queues.
- Agent-reviewed decisions are validated by `intelligent-case-ingest/1` before any case mutation.
- New cases receive independent human archive numbers `IRL-YYYY-NNNNNN` plus stable machine case IDs.
- New-format cases receive a named professional workspace and `CASE-INDEX.json`.
- Authenticated snapshot bytes are copied into deterministic legal-document categories.
- Client/opponent/witness/expert/court statements are stored as attributed statements with `ATTRIBUTED_NOT_ESTABLISHED`; ingest cannot promote them to established facts.
- Successful raw intake moves to PROCESSED only after hash checks; unresolved material moves to UNRESOLVED without case mutation.
- Ingest receipts are deterministic/idempotent and hash/snapshot bound.

## Tests
Focused Archive/Ingest/Director/Security regression: `44/44 PASS`.
Full Director suite: `173/173 PASS`.
Synthetic Director E3: archive number, categorized judgment, CASE-INDEX, CASE.md archive number, statement provenance, processed queue, inventory visibility, case verification and idempotency all `true`.

## Security / privacy
- INBOX processed/unresolved paths cannot be recaptured as active input.
- Case workspace/category reparse points fail closed.
- Processed queue reparse escapes fail closed.
- Categorized copies remain SHA-256 bound to authenticated snapshot bytes.
- Protected Legal Core / Project Source diff count: `0`.
- Private Case Vault paths tracked in candidate: `0`.
- No new model/provider/network runtime dependency.
- `gitleaks`: `UNAVAILABLE`; no PASS claim is made.
- Test fixtures contain synthetic identities only.

## Private-data boundary
No existing private CASE/INBOX content was migrated or categorized during this implementation Stage. Candidate validation uses synthetic temporary vaults. Existing private case preservation remains inherited from frozen Archive Compatibility CS1.

## Acceptance still required before freeze
- five consecutive full-suite runs on final precommit tree;
- exact candidate commit/tree;
- five consecutive exact-candidate full-suite runs;
- remote SHA equality;
- one independent read-only exact-candidate review PASS.

## Final pre-candidate stability
Five independent full-suite runs were executed after the final inventory/path hardening. Each run: `173/173 PASS`.
The earlier multi-run Desktop Commander call timed out and is not counted as evidence; only the five individually observed runs above are acceptance evidence.

## Pre-candidate exact scope results
- Intended tracked files: `8`.
- Protected Legal Core / Project Source paths: `0`.
- Private Case/INBOX paths: `0`.
- Stage privacy scan hits for known private identifiers/absolute user path: `0`.
- Limited staged-diff secret scan hits: `0`.
- New network/model import hits: `0`.
- `git diff --cached --check`: `PASS`.
