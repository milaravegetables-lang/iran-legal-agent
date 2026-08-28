# VALIDATION EVIDENCE — IRAN-LEGAL-RAW-BYTE-SOURCE-EVIDENCE-001-CS1

Mode: Apply
Attempt: Corrective Successor
Parent candidate: `ea55549dfdb1d79bc288e89fab6643d23f7a803f`
Accepted pre-family baseline: `bc9c5052e209124c127a462abcb0d64d230e741a`

## Reviewer defect closed
Original review found provenance aliasing because a fabricated/pathful Project Source reference could collapse to a trusted basename. CS1 requires exact canonical references before source identity is issued.

## Canonical-reference controls
- Project Source references: exact basename only; slash/backslash/path aliases rejected.
- Legal Core references: exact POSIX `references/...` path only.
- `.`, `..`, repeated/normalized aliases and traversal are rejected.
- Exact filename case is required even on Windows.
- Snapshot/span identity uses only the canonical resolver output.

## Executed checks
- Focused source-evidence suite: `23/23 PASS`.
- Full Director suite after final fixture byte change: `88/88 PASS`.
- Five consecutive full-suite replays: `RUN1..RUN5=PASS`.
- Python compile: PASS.
- `git diff --check` against Original parent: PASS.
- Protected Legal Core/Project Sources/workflow binding/Director expansion: zero CS1 diff.
- Secret-pattern scan after false-positive fixture cleanup: `0` hits.
- New network/provider scan in `source_evidence.py`: `0` hits.
- `gitleaks`: unavailable; no PASS claimed.

## Behavioral runner evidence
Executed through `run-director.ps1` with raw UTF-8 JSON:
- canonical Project Source snapshot/find/verify: PASS;
- fabricated slash alias: REJECTED;
- `./` alias: REJECTED;
- backslash alias: REJECTED;
- Windows case alias: REJECTED.
Marker: `RAW_BYTE_SOURCE_CS1_RUNNER_E2E_PASS=True`.

## Evidence class / limits
- E2 deterministic/static + focused regression evidence.
- E3 actual PowerShell runner behavior.
- No E4 live official-law retrieval is claimed.
- `supports_verified_current` remains false for local Project Sources and Legal Core references.

Rollback: revert the CS1 commit to `ea55549...`; if CS1 reviewer materially FAILs, the Stage family is exhausted and must not receive a third patch.
