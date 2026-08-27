# Validation Evidence — IRAN-LEGAL-DETERMINISTIC-FREEZE-INFRASTRUCTURE-001 CS1

- Mode: Apply
- Attempt: Corrective Successor 1
- Accepted repo baseline: `a650f21b5c2b3efcf633147db6afa726c5074073`
- Original failed candidate / CS1 parent: `39875b3dcb43d101b3210722692abfb88e6bcdfe`
- Branch: `stage/deterministic-freeze-infrastructure-001-cs1`
- Scope: close exactly the four material findings from the Original final review.
- Runtime/Core/schema/tool/workflow mutation: zero.

## Hard behavioral evidence
- Persistent Windows test runner executed through Windows Task Scheduler task `IranLegalFreezeCS1Tests`, with durable status/log/result/exit/done artifacts outside the candidate repository.
- `py_compile`: PASS.
- Final pre-freeze CS1 Git-native hard suite: 25 executed; 25 PASS; 0 FAIL; 0 SKIP. Exact transcript is preserved in the external persistent job log.
- Git replacement refs cannot substitute candidate tree/blob reads: PASS.
- Overlapping manifest/sidecar output namespaces share locks and fail closed: PASS.
- Mode-only `100644` ↔ `100755` mutation changes candidate/freeze identities: PASS.
- Metadata accepts only explicit stable cryptographic identifiers; free-form wall-clock text is rejected: PASS.
- Same commit across paths/time/LF-CRLF materialization remains byte-identical: PASS.
- Dirty worktree, SHA mismatch, symlink/gitlink, portable path collision, output reparse, rollback and post-write race tests: PASS.
- Windows trailing-dot/trailing-space/ADS/reserved-name output aliases fail closed: PASS.
- Compact date/time-bearing Stage identifiers fail closed: PASS.
- Canonical candidate/freeze tree identities use length-framed fields and resist delimiter/newline path ambiguity: PASS.
- `git diff --check`: PASS.

## Scope / security / baseline preservation
- Modified scope is confined to `governance/deterministic-freeze/` and `evidence/deterministic-freeze-infrastructure-001/`.
- Protected-path diff against `accepted`, `workspace`, `runtime`, `.cursor`, `project-sources`: NONE.
- Remote `origin/main` verified unchanged at `a650f21b5c2b3efcf633147db6afa726c5074073` before CS1 freeze.
- Credential-word scan must be interpreted manually; no secret value or private operational data is permitted.
- `gitleaks`: unavailable unless later verified; not claimed PASS.

## Original final-review disposition
- Original exact candidate `39875b3dcb43d101b3210722692abfb88e6bcdfe`: FAIL.
- Findings: replacement-ref substitution P1; overlapping output namespace race P1; mode omission from identity P2; free-form clock metadata P2.
- CS1 regression tests directly encode all four Original scenarios.

## Pre-freeze adversarial challenge
- Read-only advisory challenge found no remaining P1 in replacement-ref, paired-lock, or executable-mode corrections.
- Advisory P2 findings for Windows output aliases, serialized clock/path context, compact Stage clock identifiers, delimiter-ambiguous tree hashing, and stale test-count evidence were corrected before freeze.
- Current hard suite includes direct regressions for those corrected advisory scenarios.

## Remaining closure gates
Freeze an exact CS1 commit from a clean worktree, reproduce byte-identical external freeze evidence from two independent worktrees of that SHA, push and verify the remote SHA, then run exactly one independent final read-only review on that frozen CS1 SHA.
