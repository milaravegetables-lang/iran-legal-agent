# Validation Evidence — IRAN-LEGAL-GIT-NATIVE-CANDIDATE-ATTESTATION-001 CS1

- Mode: Apply
- Attempt: Corrective Successor 1
- Accepted baseline: `a650f21b5c2b3efcf633147db6afa726c5074073`
- Original failed candidate / CS1 parent: `c4269671b50104b9208208775461c8e68cf182ea`
- Branch: `stage/git-native-candidate-attestation-001-cs1`
- Runtime/Core/schema/tool/workflow mutation: zero.
- Prior deterministic-freeze family remains exhausted/failed and is not modified or reused.

## Original final-review disposition
- Original exact candidate `c4269671b50104b9208208775461c8e68cf182ea`: FAIL.
- P1: `git status` may refresh/write the Git index, violating stdout-only/no-filesystem-write semantics.
- P1: `assume-unchanged` can hide a modified physical tracked file from `git status`.
- P2: the claimed NFKC regression used only ASCII case-folding and did not exercise Unicode normalization.

## CS1 deterministic checks
- `py_compile`: PASS.
- Focused suite: 16 executed; 16 PASS; 0 FAIL; 0 SKIP.
- Production attester contains no `git status` invocation: PASS.
- HEAD↔index signature mismatch: fail closed PASS.
- Physical tracked-file hashing is independent of index flags; `assume-unchanged` hidden mutation: fail closed PASS.
- Untracked non-ignored file: fail closed PASS.
- Git-index bytes and mtime before/after attestation: unchanged PASS.
- Same exact commit across different paths/time: byte-identical attestation PASS.- Replacement refs cannot substitute candidate objects: PASS.
- Mode-only committed change alters attestation identity: PASS.
- True Unicode NFKC+casefold collision (`Ａ.txt` vs `a.txt`): fail closed PASS.
- Git symlink and gitlink/non-regular entries: fail closed PASS.
- Subdirectory-as-root and malformed candidate SHA: fail closed PASS.
- Attestation contains no absolute worktree or clock fields: PASS.
- `git diff --check`: PASS.

## Scope / security
- Modified scope is confined to the same Stage contract/evidence and `governance/git-native-attestation/` production/test pair.
- Protected-path diff against `accepted`, `workspace`, `runtime`, `.cursor`, `project-sources`: must remain NONE before freeze.
- High-confidence secret-pattern scan must remain 0 hits.
- `gitleaks`: unavailable unless later verified; not claimed PASS.
- No external network call, package/dependency addition, model/provider activation, or deployment.

## Remaining closure gates
Re-run the exact hard suite after evidence alignment, verify scope/security, commit the exact CS1 candidate, generate byte-identical stdout attestations from two independent clean detached worktrees of that SHA, push/verify the remote branch, then run exactly one independent authenticated read-only final review on that exact CS1 candidate. Any material final-review defect exhausts this Stage family; no third mutation is permitted.