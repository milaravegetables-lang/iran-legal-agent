# Stage Contract — IRAN-LEGAL-GIT-NATIVE-CANDIDATE-ATTESTATION-001

- Mode: Apply
- Attempt: Corrective Successor 1
- Repository: `milaravegetables-lang/iran-legal-agent`
- Worktree: `C:\Users\milad\Desktop\q\iran-legal-git-attestation-cs1`
- Branch: `stage/git-native-candidate-attestation-001-cs1`
- Accepted baseline: `a650f21b5c2b3efcf633147db6afa726c5074073` (`origin/main`)
- Original failed candidate / CS1 parent: `c4269671b50104b9208208775461c8e68cf182ea`
- Owner authority: standing completion authority plus current explicit instruction to finish the project under governance.

## One blocker
Original final review found three material closure defects: `git status` could refresh/write the Git index, `assume-unchanged` could hide a modified physical worktree file, and the NFKC claim lacked a true normalization regression.

## Strategy / maturity / complexity
- A preserve/repair the Git-native attestation: selected; CS1 changes only the clean-candidate verifier and focused regressions for the three Original findings.
- B incremental architectural restructure: rejected; no broader structure change is required.
- C replacement: rejected; the Original architecture remains valid after bounded verifier hardening.
- Target maturity: T2 deterministic, behaviorally tested promotion infrastructure.
- Complexity budget: the same one production Python module, one focused test module, and Stage evidence only; zero runtime/domain/schema/tool/workflow mutation.

## Scope / invariants
- In scope: exact Git commit/HEAD binding; read-only HEAD↔index equality; physical tracked-file hashing against HEAD independent of index flags; untracked non-ignored detection; `--no-replace-objects`; Git tree/blob enumeration; regular-mode enforcement; portable path-collision rejection; deterministic canonical JSON on stdout; focused tests.
- Prohibited: `git status`, Git-index/object-database mutation by production code, writing attestation artifacts inside/outside the repo, output-path management, runtime/Core/Position semantics, schemas, migrations, registries, MCP, model activation, deployment, client/legal data, or revival of the exhausted freeze family.
- Canonical identity: exact 40-hex Git commit plus its Git tree object; auxiliary SHA-256 evidence is deterministic and mode/path/blob bound.
- No wall-clock time, absolute worktree path, hostname, username, provider identity, or mutable environment field may enter attestation bytes.

## NFRs / acceptance
1. Same exact commit in different clean worktrees and at different times => byte-identical stdout.
2. Replacement refs cannot alter commit/tree/blob evidence.
3. HEAD↔index mismatch, physical tracked-file mismatch (including `assume-unchanged`), untracked non-ignored files, or HEAD/SHA mismatch => fail closed.
4. Symlink/gitlink/non-regular Git entries => fail closed.
5. Mode-only change alters attestation identity.
6. A true Unicode NFKC+casefold portable path collision => fail closed.
7. stdout is the only artifact channel; production code performs no filesystem/index/object-database writes, and a behavioral regression proves Git-index bytes and mtime remain unchanged.
8. `py_compile`, focused suite, `git diff --check`, scope/protected-path checks PASS.
9. Exactly one independent authenticated read-only final reviewer on the exact frozen candidate; reviewer contract is provider-neutral and records actual model/provider.

## Rollback / stop
Rollback: abandon this branch/worktree; accepted `main` remains unchanged.
Stop on runtime/Core drift, scope expansion, nondeterminism, failed required check, or a material final-review defect. Original permits at most one Corrective Successor.
Next decision after PASS: merge this Stage, then open a genuinely new Position Kernel integration family using Git-native attestation; never treat the exhausted Position Kernel family as reset by renaming.
