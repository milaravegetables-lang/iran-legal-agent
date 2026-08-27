# Stage Contract — IRAN-LEGAL-DETERMINISTIC-FREEZE-INFRASTRUCTURE-001

- Attempt: Corrective Successor 1
- Mode: Apply
- Repository: `milaravegetables-lang/iran-legal-agent`
- Worktree: `C:\Users\milad\Desktop\q\iran-legal-freeze-infra-cs1`
- Branch: `stage/deterministic-freeze-infrastructure-001-cs1`
- Accepted repo baseline: `a650f21b5c2b3efcf633147db6afa726c5074073` (`origin/main`)
- Original failed candidate / CS1 parent: `39875b3dcb43d101b3210722692abfb88e6bcdfe`
- Owner authority: explicit continuation/completion authority in current conversation

## One highest-priority blocker
Original final review found four material closure defects: Git replacement refs could substitute objects, manifest/sidecar lock namespaces could overlap unsafely, executable-mode-only commits were absent from candidate identity, and free-form metadata could carry wall-clock text.

## Objective / invariant
Provide a repository-level deterministic freeze primitive that writes evidence strictly outside the candidate root and produces identical bytes for identical candidate bytes and explicit metadata, regardless of wall-clock time or absolute worktree path. Canonical candidate bytes are the immutable Git blob bytes of the exact 40-hex candidate commit; checkout line-ending/materialization differences are not candidate identity.

## Strategy / maturity / complexity
- Strategy A preserve current self-excluding manifest approach: rejected; cannot prove frozen evidence immutability.
- Strategy B incremental external freeze infrastructure: selected.
- Strategy C replace all existing manifests/package tooling: rejected as excessive scope.
- Target maturity: T2 deterministic, behaviorally tested infrastructure; no live/external integration.
- Complexity budget: one production Python module, one test module, documentation/evidence only; zero runtime/domain/schema/tool-registry mutations.
## Scope / prohibitions
In scope: canonical governed-file enumeration for freeze, deterministic JSON serialization, explicit stage/candidate metadata, candidate tree hash/count, per-file hashes/sizes, freeze-record hash sidecar, fail-closed output-location and path checks, focused behavioral tests.

Prohibited: Position Kernel semantics, accepted Routing/Core/runtime bytes, schemas/migrations, 58-tool registry, workflow registry, model/provider activation, MCP, client data, external legal action, deployment, and modification/promotion of failed Position Kernel candidate bytes.

## NFRs / acceptance
1. Same candidate bytes + same explicit metadata => byte-identical freeze manifest across repeated runs separated in time.
2. Same candidate bytes in different absolute directories => byte-identical freeze manifest.
3. Output inside candidate root => fail closed.
4. Symlink/non-regular governed entries => fail closed.
5. Candidate mutation changes tree hash and freeze bytes.
6. Freeze manifest contains no wall-clock timestamp or absolute candidate path.
7. `.sha256` sidecar equals SHA-256 of exact freeze-manifest bytes.
8. `py_compile`, focused unit suite, repository scope check and baseline preservation checks pass.
9. One independent read-only Codex review on exact frozen Git SHA.

## Rollback / reviewer / stop
Rollback: abandon this branch/worktree; accepted `main` remains untouched.
Independent reviewer: Codex, read-only, highest verified reasoning effort available, not author of mutation.
Stop on any runtime/Core drift, non-determinism, remaining material reviewer defect after Corrective Successor, or attempt-ceiling exhaustion.
Next owner-controlled decision after PASS: authorize a genuinely new Position Kernel integration Stage that consumes this accepted freeze infrastructure; failed Position Kernel Stage family remains closed and donor-only.
