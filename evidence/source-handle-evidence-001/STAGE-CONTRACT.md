# STAGE CONTRACT — IRAN-LEGAL-SOURCE-HANDLE-EVIDENCE-001

Mode: Apply
Attempt: Original
Baseline: `bc9c5052e209124c127a462abcb0d64d230e741a`
Architecture: B — incremental trust-boundary replacement.

## One blocker
Model-controlled source-reference strings remain unsafe as an evidence identity boundary. Sanitizing aliases is exhausted; the model must not choose filesystem/reference identity directly.

## Objective
Create a Director-issued Source Handle Catalog derived only from the protected coverage/workflow source packet. External operations select a `source_handle_id`, never a raw source reference/path.

## Invariants
- Catalog membership is derived internally from selected coverage/workflow records.
- Canonical source path/class/reference are computed by Director from trusted roots and protected registry data.
- Handle identity binds canonical path, source class, raw SHA-256 and byte length.
- Snapshot/find/verify accept only a current catalog handle.
- Raw byte offsets/hashes preserve CRLF/LF/BOM/Persian exactly.
- Duplicate text is explicit; no first-match guessing.

## Scope / prohibitions
Allowed: standalone source-handle module, Director operations, focused tests, Stage evidence.
Prohibited: exhausted Semantic/Raw-Byte families, Protected Legal Core, coverage/workflow registries, Project Sources, network/model-provider/deployment changes.

## Acceptance
- No external raw reference/path accepted by handle snapshot/find/verify operations.
- Unknown/forged/stale handle fails closed.
- Cross-packet handle replay fails.
- Source tamper invalidates the old handle/span.
- CRLF/LF, Persian UTF-8, BOM and duplicate-text raw-byte tests pass.
- Full prior suite remains green; five consecutive replays pass.
- Actual PowerShell runner positive/adversarial E2E passes.
- Compile/diff/protected/security checks pass.
- One independent read-only reviewer PASSes exact frozen commit.

Rollback: revert Stage commit to `bc9c505...`; no schema/data migration.
Reviewer: independent exact-candidate read-only reviewer.
Stop: protected mutation, regression, trust-boundary bypass, or material reviewer FAIL.
