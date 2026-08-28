# STAGE CONTRACT — IRAN-LEGAL-RAW-BYTE-SOURCE-EVIDENCE-001

Mode: Apply
Attempt: Original
Baseline: `bc9c5052e209124c127a462abcb0d64d230e741a`
Target: ChatGPT Director source-evidence boundary only.

## One blocker
The accepted Director has no deterministic primitive that binds a cited legal-source span to the exact raw source bytes. Model-supplied decoded-text offsets/strings cannot safely establish exact authority provenance.

## Architecture decision
Option B — incremental boundary addition. Add a standalone Source Evidence subsystem; do not modify/revive the exhausted Semantic Graph family.

## In scope
- Trusted source classification from Director-resolved repository roots.
- Raw-byte source snapshot identity.
- Strict UTF-8 text retrieval without newline normalization.
- Director-issued content-addressed span tokens with raw byte start/end/hash.
- Span verification/replay protection and focused tests/runner operations.

## Prohibited
- No `semantic_trace.py` or failed semantic-family mutation.
- No Protected Legal Core/coverage/workflow registry/Project Source edits.
- No live network/official-source adapter claims.
- No runtime model-provider dependency.
- No deployment in this Stage.

## Invariants
- Source bytes are read as bytes; line endings are never normalized for identity/span calculation.
- `source_snapshot_id` is derived from exact source SHA-256 and trusted source class/reference.
- Every text span carries Director-issued `span_id`, `byte_start`, `byte_end`, raw `span_sha256`, decoded text and decoded-text SHA.
- Span boundaries are valid UTF-8 boundaries and re-verify against current exact source bytes.
- A span token cannot be replayed against another source/reference/snapshot.
- Unsupported/non-UTF-8 text fails closed; no false text completeness.
- Local Project Sources and Legal Core references never prove `VERIFIED_CURRENT` in this Stage.

## Acceptance
- Prior accepted regression suite remains green.
- New tests cover CRLF/LF, Persian UTF-8, UTF-8 BOM, duplicate text ambiguity, source tamper, forged span ID, cross-source replay, malformed request types, path/source authorization and binary/invalid UTF-8 fail-closed.
- Five consecutive deterministic full-suite passes.
- PowerShell runner positive + adversarial E2E passes.
- Compile/diff/protected-surface/secret checks pass.
- One independent read-only reviewer PASSes the exact frozen commit.

Rollback: revert the Stage commit to `bc9c505...`; no data/schema migration.
Reviewer: independent read-only exact-candidate reviewer.
Stop: protected-surface mutation, regression, span-byte mismatch, or reviewer material FAIL.
