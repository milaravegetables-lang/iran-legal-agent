# VALIDATION EVIDENCE — SEMANTIC CLAIM/EVIDENCE/AUTHORITY CS1

Exact pre-freeze parent: `21c0007be51f1498021c651e885d6d265184fc5c`
Attempt: Corrective Successor

## Reviewer defects reproduced and closed
1. Project Source self-promotion to `OFFICIAL_CURRENT` → rejected by trusted source-class/currentness capability.
2. Arbitrary authority span text → replaced by exact source `start/end/sha256` validation.
3. Same immutable evidence anchor under different evidence IDs across claims → detected by anchor fingerprint; explicit cross-claim reuse required.
4. Archived document without matching `relevant_case_ids` + exact `archive_case_reads` hashes → rejected.
5. Malformed semantic IDs/lists → deterministic semantic errors instead of crash.

## Executed checks
- Full deterministic suite: `82/82 PASS`.
- Five consecutive full-suite replays: `RUN1..RUN5=PASS`.
- Python compile: PASS.
- `git diff --check`: PASS.
- Protected `stages/**` / Project Sources / frozen runtime surfaces: zero diff.
- Secret-pattern scan: zero hits.
- `gitleaks`: unavailable; no PASS claimed.

## Real runner E2E
Executed through `integration/chatgpt-director/run-director.ps1` using raw UTF-8 stdin:
- Valid bilateral semantic analysis: PASS.
- Fake currentness/source-class promotion: REJECTED.
- Forged source span SHA: REJECTED.
- Cross-claim identical-anchor reuse without declaration: REJECTED.
- Malformed semantic ID object: REJECTED without crash.
- Archived evidence without preflight archive read: REJECTED.

Marker: `SEMANTIC_CS1_RUNNER_E2E_PASS`.

Evidence classes: E2 deterministic/static + E3 behavioral runner. No live legal-source/runtime acceptance is claimed by this Stage.
