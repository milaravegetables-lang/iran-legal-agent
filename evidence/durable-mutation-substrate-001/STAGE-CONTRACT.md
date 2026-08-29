# STAGE CONTRACT — IRAN-LEGAL-DURABLE-MUTATION-SUBSTRATE-001

Mode: Apply
Attempt: Original
Baseline: `23cbbf576dc21be4ce492b2994049d5488d5ef3e`
Baseline tree: `4e77591984b09575dc0295d29addb69b02e193bd`
Authority: Owner explicitly authorized a genuinely new architecture objective to fix the proven crash/replay defects.

## One highest-priority blocker
`NO_WRITE_AHEAD_DURABLE_MUTATION_SUBSTRATE`: side effects such as durable document placement can occur before a recoverable intent record binds the exact resolved operation context.

## Architecture decision
- Maturity: T2 → T3.
- Complexity: High; private legal evidence + identity/routing + crash recovery.
- Choice: Option C, bounded replacement of persistence choreography only.
- Business/legal semantics, accepted ingest behavior, Protected Legal Core, and private case data are preserved.
## Scope
- Add a reusable stdlib-only durable mutation substrate with write-ahead intent before irreversible side effects.
- Bind transaction identity to canonical request fingerprint plus resolved-context fingerprint.
- Support deterministic file materialization with expected SHA/size and metadata checkpoints.
- Support restart reconciliation: complete safe planned effects, recognize exact already-applied effects, or fail closed on conflict.
- Migrate active Case Ingest categorized document placement to the substrate as the first production consumer.
- Add focused crash/tamper/adversarial tests and compatibility regression.

## Prohibitions
- No Matter/Proceeding production code is introduced in this Stage.
- No third attempt of the exhausted Matter Stage family.
- No private case content, Protected Legal Core, Project Source, Criminal Stage files, runtime model/provider/network dependency, destructive migration, or deletion of user-owned raw evidence.
## Invariants / NFRs
- Journal intent is durable before any managed destination file is created/replaced.
- Same transaction ID + different request fingerprint or resolved-context fingerprint fails closed.
- A committed replay verifies the current durable effect against the committed manifest; it does not silently accept tamper.
- Recovery never invents identity by filename/name and never deletes raw user evidence.
- Managed paths must remain within configured roots and reject reparse/symlink leaves and parents.
- Evidence bytes are SHA-256 bound; all recovery actions are idempotent.

## Acceptance / checks
- Crash injection before/after journal, temp copy, final replace, metadata save, queue move and final receipt.
- Tamper tests for resolved context, destination bytes and committed manifest.
- Existing ingest tests remain compatible; full Director suite passes.
- `py_compile`, `git diff --check`, scope/privacy/secret/model-network scans.
- Five exact final-tree runs, one candidate, five exact-candidate runs, remote SHA equality, one independent read-only exact-diff review.

Rollback: discard this isolated worktree/branch; accepted main remains `23cbbf5…`.
Reviewer: independent exact-diff read-only reviewer.
Stop: substantive Original review FAIL permits at most one Corrective Successor for this new substrate family.