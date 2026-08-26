# Position Kernel CS1 — Validation Evidence

Stage: `IRAN-LEGAL-ELEMENT-BURDEN-POSITION-KERNEL-001-CS1`
Baseline: `2de1dcba78e2607e1c2a5fde00f7b8437da201da`
Mode: Apply; pre-freeze validation.

## Corrective scope
- Root cause: stale candidate manifest hash and a manifest builder still targeting the older Routing stage.
- Mutation: Position-Kernel-specific reproducible manifest builder plus regenerated manifest identity only.
- Runtime logic delta: 0.
- Reconciliation test delta: 0.
- Schema/routing/tool-registry/workflow-registry delta: 0.

## Deterministic checks
- Builder `py_compile`: PASS, exit 0.
- Manifest self-check: PASS.
- Candidate governed tree: `9938e84440f11f6c7451627071723da20495116bcc5c122f003b0b454ce35313` / 295 files.
- Runtime preservation: `8d0c9a17a8e67eb4d4d868d2237be0456670b031a68489048323f73f92da14fc` / 256 files, BYTE_IDENTICAL.
- `git diff --check`: PASS after byte-exact UTF-8/LF manifest output.

## Behavioral/regression checks
- Focused Position Kernel: 11/11 PASS, exit 0.
- Full reconciliation: 154/154 PASS, exit 0.
- Full preserved runtime: 155 tests, PASS with 4 pre-existing documented live-evidence skips, exit 0.
- Pending skips: Actual Model, ChatGPT Live, Human Gold, Official Source Live; none counted as PASS/live evidence.

## Scope/security checks
- Runtime diff versus Original baseline: 0 files.
- Reconciliation test diff versus Original baseline: 0 files.
- Tracked `formal_reasoning`/failed-donor subtree: 0.
- Tracked private-data/cache/database/compiled artifacts: 0.
- `gitleaks`: unavailable in PATH; not claimed as run.
- Independent fallback scan of 5 changed/untracked CS1 files: 0 secret-pattern hits.
- Runtime regression includes `test_no_literal_secret_in_source`: PASS.

## Review gate
No independent-review disposition is recorded here. After final commit/freeze, exactly one independent read-only Codex review must bind to that exact commit. No candidate bytes may change after freeze.
