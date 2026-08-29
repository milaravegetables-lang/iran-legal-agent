# Validation Evidence — Durable Mutation Substrate 001

Stage family: `IRAN-LEGAL-DURABLE-MUTATION-SUBSTRATE-001`
Mode: Apply
Attempt: Original
Baseline: `23cbbf576dc21be4ce492b2994049d5488d5ef3e`
Maturity target: T2 → T3
Complexity: High

## E1 — artifacts
- New local filesystem substrate: `integration/chatgpt-director/durable_mutation.py`.
- Active Case Ingest adopts the substrate only for categorized document materialization/recovery.
- Control journals live under private CaseArchive root, outside the repository.
- Synthetic adversarial tests only; no real case data is included.

## E2 — static/focused checks observed
- `py_compile`: PASS for substrate, CaseArchive, and adversarial test module.
- `git diff --check`: PASS before this evidence artifact was written.
- Changed scope before evidence: CaseArchive + substrate + synthetic tests + Stage evidence only.
- Protected/governance/private-case paths in diff: 0.
- Runtime model/network import scan: 0 hits.
- `gitleaks`: unavailable; no PASS claimed.

## E3 — behavioral evidence observed
- Accepted ingest baseline before substrate mutation: `18/18 PASS`.
- Adversarial substrate/recovery suite after final replay-binding fix: `14/14 PASS`.
- Focused substrate + ingest + security regression: `37/37 PASS`.
- Full Director suite after final replay-binding fix: `191/191 PASS`.
- Crash after durable DOC materialization but before Case metadata save: restart restores exactly one physical DOC and one Case document record; retry remains idempotent.
- Committed destination byte tamper: replay fails closed.
- Same transaction ID with changed request/context: fails closed.
- Destination collision, path escape, journal reparse, destination parent/leaf reparse: fail closed in synthetic tests.
- Planning failure before journal persistence leaves no managed destination.
- Journal-only interruption recovers exact authenticated destination without deleting source evidence.

## Defect discovered before candidate
A synthetic receipt-pointer swap proved that a committed receipt could reference a different valid durable transaction. This was reproduced as a failing test before candidate creation, then fixed by binding committed replay to deterministic transaction ID, ingest ID, decision SHA, snapshot ID/SHA, Case ID and document ID. The regression test now passes.

## Candidate gate still required
- Re-run compile/diff/scope/privacy/secret/model-network checks on the evidence-bearing final tree.
- Five consecutive full-suite PASS runs on the exact pre-candidate tree.
- One candidate commit only for this Original attempt.
- Five full-suite PASS runs on the exact candidate.
- Push and prove remote SHA equals local SHA.
- Independent read-only exact-diff review; infrastructure failure is not a verdict.
