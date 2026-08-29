# STAGE CONTRACT — IRAN-LEGAL-MATTER-PROCEEDING-TOPOLOGY-001

Mode: Apply
Attempt: Original
Baseline: `23cbbf576dc21be4ce492b2994049d5488d5ef3e`
Maturity: T2→T3 bounded incremental restructure (Option B)
Complexity: high; private legal identity/routing data.

## One highest-priority blocker
Case Archive is document-centric and cannot yet represent one underlying legal matter with multiple related proceedings, changing party roles, appeals/enforcement, reciprocal actions, or judge-discipline complaints without conflating them.

## Scope
- Add stable Entity, Matter and Proceeding identities above canonical Case Archive.
- Make party roles proceeding-scoped, never global entity attributes.
- Link related proceedings with explicit typed edges.
- Bind each new writable Case to exactly one Matter and one Proceeding.
- Reference cross-proceeding documents by case/document/SHA, without duplicate authority.
- Expose Matter search/get/verify and deterministic ingest topology binding.

## Invariants
- Canonical document bytes remain in Case Archive; Matter/Proceeding stores references and topology only.
- One entity may have different roles across proceedings; name similarity never auto-merges identities.
- A Case cannot be silently rebound to another Matter or Proceeding.
- Cross-proceeding document references are allowed only within the same Matter and must preserve SHA-256 identity.
- `CRIMINAL`, `CIVIL`, `APPEAL`, `ENFORCEMENT`, and `JUDGE_DISCIPLINE` remain distinct proceedings.
- Legacy cases remain read-only; no destructive migration in this Stage.
- Existing Intelligent Ingest PENDING→COMMITTED crash recovery remains valid and topology binding must be retry-idempotent.

## NFR / prohibitions
- Privacy: no real case content in Git/tests/evidence.
- Security: fail closed on path/reparse escape and cross-matter references.
- Reliability: deterministic binding IDs; retry must not duplicate Matter/Proceeding/Entity records.
- Compatibility: preserve accepted Archive/Ingest behavior.
- No Protected Legal Core or Project Source mutation.
- No model/provider/network runtime dependency.

## Acceptance
- Synthetic E3 covers criminal→civil→judge-discipline linkage with role reversal and judgment trigger reference.
- Adversarial tests cover cross-matter reference, rebinding, unknown relation target, global-role pollution, and reparse paths.
- Focused topology/ingest tests PASS.
- Full Director suite PASS five consecutive times pre-candidate and five times on exact candidate.
- Scope/privacy/secret checks PASS or are honestly reported unavailable.
- One independent read-only exact-diff reviewer returns PASS.

Reviewer: independent read-only exact-candidate reviewer.
Rollback: discard this Stage candidate; accepted baseline `23cbbf5...` remains intact.
Stop: substantive Original FAIL permits at most one Corrective Successor; substantive CS1 FAIL ends the Stage family.
