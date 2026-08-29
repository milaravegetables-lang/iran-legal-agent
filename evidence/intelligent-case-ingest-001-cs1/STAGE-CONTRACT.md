# STAGE CONTRACT — IRAN-LEGAL-INTELLIGENT-CASE-INGEST-001

Mode: Apply
Attempt: Corrective Successor 1 (final allowed)
Failed Original: `36382b8b89232b68ad13aff0130e160c1972a46d`
Original parent: `bb3e7b49912bbd6bb7e3081bcc5bdfac5d1df9e7`

## One blocker
Independent review found three material intake-queue defects: Windows case-variant queue bypass, reparse/collision targets that could falsify movement, and a crash window after raw movement but before durable receipt persistence.

## Scope
- Treat PROCESSED/UNRESOLVED names case-insensitively.
- Reject queue roots, target directories, and target entries that are reparse points.
- Reject a pre-existing regular queue target while the active raw source still exists.
- Add durable PENDING → COMMITTED ingest receipt state.
- Recover deterministically after interruption before final receipt persistence.
- Preserve idempotent case/document/statement/event mutation on recovery.

## Prohibitions
- No Protected Legal Core or Project Source mutation.
- No private case data in Git/tests/evidence.
- No Matter/Proceeding topology or Criminal specialist mutation in this Stage.
- No third mutation attempt.
## Invariants
- Every decision remains snapshot/hash bound.
- A queue target never substitutes for a still-active raw source.
- PENDING receipts are recoverable; COMMITTED receipts are idempotent terminal records.
- Recovery never duplicates case, document, statement, or event records.
- Attributed statements remain `ATTRIBUTED_NOT_ESTABLISHED`.

## Acceptance
- Focused tests reproduce and close all three reviewer findings.
- Full Director suite passes five consecutive pre-candidate and exact-candidate runs.
- Synthetic crash injection proves recovery from PENDING after raw move.
- Exact candidate has zero Protected Legal Core, Project Source, private-case, model/provider/network diff.
- Independent exact-candidate review returns PASS.

Rollback: discard CS1 branch/worktree and retain failed Original only as audit evidence.
Stop: any substantive CS1 reviewer FAIL ends this Stage family as FAIL; no third attempt.
