# IRAN-LEGAL-MATTER-PROCEEDING-TOPOLOGY-001 — CS1 Validation Evidence

- Mode: Apply
- Attempt: Corrective Successor 1 (final allowed attempt)
- Baseline: `c04163b5947decdfcbbef404d9c28ce556d9722e`
- Original parent: `23cbbf576dc21be4ce492b2994049d5488d5ef3e`
- One blocker addressed: Original independent review found four material Matter/Proceeding persistence/compatibility defects.

## Corrective scope

1. Fail closed on MATTER/PROCEEDING JSON/MD leaf reparse points and all topology control files.
2. Add durable topology transaction journal plus deterministic restart/retry reconciliation; no multi-file atomicity claim.
3. Bind replay to canonical topology SHA-256 and stable reserved Matter/Proceeding identity/day.
4. Preserve exact replay of already-COMMITTED pre-topology ingest receipts while rejecting new active writes without topology.
5. Link legacy read-only cases externally without modifying legacy CASE/document bytes.
6. Prevent committed replay from rolling back later proceedings.

## Observed E2/E3 evidence

- Python compile: PASS on current CS1 implementation/tests.
- Original topology/security/director/ingest-CS1 focused regression: 18/18 PASS after correction.
- CS1 adversarial suite: 10/10 PASS.
- Full Director regression after final replay correction: 201/201 PASS.
- Crash injection recovered after MATTER.json, PROCEEDING.md, and MATTER-INDEX.json persistence failures.
- Legacy byte-preservation, cross-Matter rejection, midnight identity stability, binding fingerprint mismatch, and committed replay preservation all PASS.
## Scope / privacy / dependency evidence

- Changed Stage files before this evidence file: 4.
- Protected Legal Core / Project Source path matches: 0.
- Private Case Vault path matches: 0.
- Limited secret-pattern hits: 0.
- Runtime model/network import hits: 0.
- `gitleaks`: unavailable; no PASS claimed.
- Synthetic fixtures only; no real case names, court identifiers, or private evidence are included in Git tests/evidence.

## Final gates

- Five observed full-suite runs immediately before this evidence-only update each returned 201/201 PASS; these do not substitute for the exact final-tree gate below.
  1. 201/201 PASS — 21.819s
  2. 201/201 PASS — 22.479s
  3. 201/201 PASS — 22.555s
  4. 201/201 PASS — 22.533s
  5. 201/201 PASS — 23.120s
- Exact final-tree five-run gate remains required after this evidence file is frozen; no further file edits are permitted before candidate creation.
- Five full-suite runs are then required on the exact candidate.
- Remote Stage SHA must equal local candidate SHA.
- One independent exact-diff read-only review must return PASS; CS1 has no further corrective attempt.

No Stage PASS is claimed by this file before all final gates complete.
