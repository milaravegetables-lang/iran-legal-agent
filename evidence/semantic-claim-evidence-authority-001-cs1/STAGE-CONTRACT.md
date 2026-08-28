# STAGE CONTRACT — IRAN-LEGAL-SEMANTIC-CLAIM-EVIDENCE-AUTHORITY-GRAPH-001-CS1

Mode: Apply
Attempt: Corrective Successor
Parent candidate: `21c0007be51f1498021c651e885d6d265184fc5c`
Accepted pre-family baseline: `bc9c5052e209124c127a462abcb0d64d230e741a`
Target: ChatGPT Director semantic trace only.

## One blocker
Semantic provenance is not fully trusted/fail-closed: Project Sources can be self-promoted to current law, authority spans are not byte-bound, identical evidence anchors can evade cross-claim reuse controls via different IDs, archived evidence can bypass archive-read proof, and malformed semantic IDs can crash validation.

## Objective / invariants
- Derive source class/currentness capability from Director-resolved packet metadata, never model labels.
- Bind READ_SOURCE authority to exact source hash plus exact start/end/span SHA-256.
- Detect cross-claim reuse by immutable evidence anchor fingerprint, not evidence ID.
- Require exact archive preflight case-read hashes before archived evidence is admissible.
- Malformed semantic ID/list payloads fail closed with deterministic errors, never process crashes.

## Scope / prohibitions
Allowed: `case_director.py`, `semantic_trace.py`, focused Director tests, Stage evidence.
Prohibited: Protected Legal Core, frozen workflow/coverage registries, Project Sources, model/network runtime, deployment, private case data in Git.

## Acceptance
- All prior regressions pass plus five reviewer-defect regressions.
- Five consecutive deterministic full-suite passes.
- Real PowerShell runner positive path passes and all five reviewer attacks are rejected.
- `git diff --check`, compile, secret-pattern scan and protected-surface checks pass.
- Exact frozen candidate receives one independent read-only review.

Rollback: revert the CS1 commit to `21c0007...`; accepted pre-family baseline remains `bc9c505...`.
Reviewer: independent read-only reviewer that did not author this mutation.
Stop: reviewer material FAIL ends this Stage family; no third attempt.
