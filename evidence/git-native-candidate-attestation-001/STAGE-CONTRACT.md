# Stage Contract — IRAN-LEGAL-GIT-NATIVE-CANDIDATE-ATTESTATION-001

- Mode: Apply
- Attempt: Original
- Repository: `milaravegetables-lang/iran-legal-agent`
- Worktree: `C:\Users\milad\Desktop\q\iran-legal-git-attestation-001`
- Branch: `stage/git-native-candidate-attestation-001`
- Baseline: `a650f21b5c2b3efcf633147db6afa726c5074073` (`origin/main`)
- Owner authority: standing completion authority plus current explicit instruction to finish the project under governance.

## One blocker
Accepted `main` lacks a portable deterministic candidate-attestation/promotion gate after the prior deterministic-freeze family exhausted its Original+CS1 attempts.

## Strategy / maturity / complexity
- A preserve/repair prior freeze helper: rejected; family exhausted and patching would be a prohibited third attempt.
- B incremental reuse of prior helper: rejected; it would retain the failed Windows output-path responsibility.
- C bounded replacement: selected; Git object identity is authoritative and the tool emits deterministic evidence to stdout only.
- Target maturity: T2 deterministic, behaviorally tested promotion infrastructure.
- Complexity budget: one production Python module, one focused test module, Stage evidence only; zero runtime/domain/schema/tool/workflow mutation.

## Scope / invariants
- In scope: exact Git commit/HEAD binding, clean-worktree requirement, `--no-replace-objects`, Git tree/blob enumeration, regular-mode enforcement, portable path-collision rejection, deterministic canonical JSON on stdout, cryptographic tree evidence, focused tests.
- Prohibited: writing attestation artifacts inside/outside the repo, output-path management, runtime/Core/Position semantics, schemas, migrations, registries, MCP, model activation, deployment, client/legal data, or revival of the exhausted freeze family.
- Canonical identity: exact 40-hex Git commit plus its Git tree object; auxiliary SHA-256 evidence is deterministic and mode/path/blob bound.
- No wall-clock time, absolute worktree path, hostname, username, provider identity, or mutable environment field may enter attestation bytes.

## NFRs / acceptance
1. Same exact commit in different clean worktrees and at different times => byte-identical stdout.
2. Replacement refs cannot alter commit/tree/blob evidence.
3. Dirty worktree or HEAD/SHA mismatch => fail closed.
4. Symlink/gitlink/non-regular Git entries => fail closed.
5. Mode-only change alters attestation identity.
6. NFKC+casefold portable path collision => fail closed.
7. stdout is the only artifact channel; production code performs no filesystem writes.
8. `py_compile`, focused suite, `git diff --check`, scope/protected-path checks PASS.
9. Exactly one independent authenticated read-only final reviewer on the exact frozen candidate; reviewer contract is provider-neutral and records actual model/provider.

## Rollback / stop
Rollback: abandon this branch/worktree; accepted `main` remains unchanged.
Stop on runtime/Core drift, scope expansion, nondeterminism, failed required check, or a material final-review defect. Original permits at most one Corrective Successor.
Next decision after PASS: merge this Stage, then open a genuinely new Position Kernel integration family using Git-native attestation; never treat the exhausted Position Kernel family as reset by renaming.
