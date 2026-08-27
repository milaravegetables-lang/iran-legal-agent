# Validation Evidence — IRAN-LEGAL-GIT-NATIVE-CANDIDATE-ATTESTATION-001

- Mode: Apply
- Attempt: Original
- Baseline: `a650f21b5c2b3efcf633147db6afa726c5074073`
- Branch: `stage/git-native-candidate-attestation-001`
- Runtime/Core/schema/tool/workflow mutation: zero.
- Prior deterministic-freeze family remains exhausted/failed and is not modified or reused.

## Deterministic checks
- `py_compile`: PASS.
- Focused suite: 12 executed; 12 PASS; 0 FAIL; 0 SKIP.
- Same exact commit across different paths/time: byte-identical attestation PASS.
- Replacement refs cannot substitute candidate objects: PASS.
- Dirty worktree and existing non-HEAD candidate: fail closed PASS.
- Mode-only mutation changes identity: PASS.
- NFKC+casefold path collision: fail closed PASS.
- Git symlink and gitlink/non-regular entries: fail closed PASS.
- Subdirectory-as-root: fail closed PASS.
- Attestation contains no absolute worktree or clock fields: PASS.
- Production module has no artifact-write primitive: PASS.
- `git diff --check`: PASS.

## Scope / security
- Staged scope before evidence file: Stage contract + one production module + one focused test module only.
- Protected-path staged diff against `accepted`, `workspace`, `runtime`, `.cursor`, `project-sources`: NONE.
- High-confidence secret-pattern scan: 0 hits.
- `gitleaks`: unavailable in PATH; not claimed PASS.
- No external network call, package/dependency addition, model/provider activation, or deployment.

## Closure gates
Commit the exact candidate from a clean worktree, generate byte-identical attestations from two independent clean worktrees of that SHA, push/verify the remote branch, then run exactly one independent authenticated read-only final review on that exact candidate. Reviewer selection is capability-based/provider-neutral; the actual model/provider must be recorded.
