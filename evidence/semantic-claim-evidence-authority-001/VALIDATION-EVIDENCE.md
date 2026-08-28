# Validation Evidence — Semantic Claim/Evidence/Authority Graph

Baseline: `bc9c5052e209124c127a462abcb0d64d230e741a`
Stage family: `IRAN-LEGAL-SEMANTIC-CLAIM-EVIDENCE-AUTHORITY-GRAPH-001`

## Executed checks
- Python compile: PASS.
- Full regression: 78/78 PASS.
- Five consecutive full runs: PASS.
- Raw PowerShell runner E2E: PASS.
- Missing reciprocal semantic branch: rejected.
- Missing authority route: rejected.
- Unknown evidence: rejected.
- Case-text span hash forgery: rejected.
- Authority source hash forgery: rejected.
- Missing/extra semantic edge: rejected.
- Extra source_usage cannot authorize authority outside source packet: rejected.
- Project Source cannot self-promote to VERIFIED_CURRENT: rejected.
- Orphan authority: rejected.
- Semantic list type-confusion: fail-closed without crash.
- NOT_RELEVANT local unit reused as evidence: rejected.
- Explicit UNSUPPORTED element remains structurally complete without promotion to proved.
- `git diff --check`: PASS.
- Protected Legal Core/Project Sources/canonical workflow registry diff: 0.

## Evidence class
E2 static + E3 local behavioral. Official-law/live currentness remains outside this Stage and is not claimed.

Pending before freeze: exact commit/tree and one independent read-only review.