# Validation Evidence — Content-Bound Evidence

Candidate baseline: `b75f938e39cd4e4009a364bbf06e838a83d71cc5`
Stage family: `IRAN-LEGAL-CONTENT-BOUND-EVIDENCE-001`

## Executed checks
- Python compile: PASS.
- Deterministic regression: 64/64 PASS, five consecutive runs.
- Raw UTF-8 PowerShell runner E2E: PASS.
- Complete content-bound analysis: PASS.
- Missing review unit: rejected.
- Forged unit SHA binding: rejected.
- Cross-retrieval assessment replay: rejected.
- Cross-Plan retrieval verification: rejected.
- ABA/live-file capture regression inherited and PASS.
- `_`-prefixed evidence inclusion: PASS.
- PDF/binary content claim: fail-closed pending specialized audit.
- `git diff --check`: PASS.
- Protected `stages/**`, `workspace/project-sources/**`, canonical workflow registry: zero diff.
- Secret-pattern hits: 0.

## Evidence level
E2/E3 local deterministic and behavioral evidence. No official-law Live acceptance claimed.

## Pending before release
Exact commit/tree, one independent read-only review, remote exact SHA, deployment and post-deploy replay.
