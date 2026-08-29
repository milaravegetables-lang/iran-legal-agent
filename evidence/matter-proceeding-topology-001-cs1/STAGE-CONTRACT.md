# STAGE CONTRACT — IRAN-LEGAL-MATTER-PROCEEDING-TOPOLOGY-001 CS1

Mode: Apply
Attempt: Corrective Successor 1 (final allowed attempt)
Baseline / Original candidate: `c04163b5947decdfcbbef404d9c28ce556d9722e`
Original parent: `23cbbf576dc21be4ce492b2994049d5488d5ef3e`

## One highest-priority blocker
`ORIGINAL_REVIEW_MATERIAL_DEFECTS`: exact-diff review found containment, crash/recovery, replay-integrity and backward-idempotency defects that prevent freezing the Matter/Proceeding Stage.

## Exact corrective scope
- Reject reparse/symlink leaf files for Matter/Proceeding JSON/Markdown and control reads.
- Add deterministic recovery/reconciliation for partial Matter-store persistence before normal use.
- Make NEW Matter/Proceeding IDs stable across day/year boundaries and retries.
- Bind every deterministic topology replay to an exact topology SHA-256 fingerprint.
- Preserve replay of already-COMMITTED pre-topology ingest receipts without allowing any new active ingest mutation without topology.
- Add non-destructive external topology linkage for legacy read-only cases; never rewrite legacy CASE.json/CASE.md.
- Extend verify/inventory/search to understand legacy external linkage and recovered state.
## Invariants / prohibitions
- Canonical document bytes remain in Case Archive; Matter store holds topology/reference state only.
- New-format Case has exact Matter/Proceeding back-reference; legacy Case remains byte-for-byte read-only and is linked externally.
- New active ingest without topology remains fail-closed.
- A retry cannot change topology while reusing a binding/ingest identity.
- Recovery may heal partial internal control state but may not infer/merge entity identity by name.
- No Protected Legal Core, Project Source, private case content, Criminal Stage mutation, runtime model/provider/network dependency, or destructive migration.

## Acceptance
- Targeted tests cover leaf reparse, partial-save recovery, day-boundary replay, topology-fingerprint mismatch, old COMMITTED receipt replay, legacy external linkage, and no legacy-byte mutation.
- Focused Matter/Ingest/Security suite PASS.
- Full Director regression PASS five times on exact final pre-candidate tree.
- `git diff --check`, compile, scope/privacy/secret/model-network checks pass as actually run; unavailable scanners remain explicitly unavailable.
- One CS1 candidate only; five exact-candidate full runs PASS; remote SHA equals local SHA.
- One independent read-only exact-diff reviewer returns PASS. No third attempt exists.

Rollback: discard CS1 and retain Original audit commit plus accepted pre-Stage baseline.
Reviewer: independent read-only exact-CS1 candidate reviewer.
Stop: any substantive CS1 review FAIL => Stage family FAIL/non-recoverable under current authorization.