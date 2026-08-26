# Validation Evidence — IRAN-LEGAL-DETERMINISTIC-FREEZE-INFRASTRUCTURE-001

- Mode: Apply
- Baseline: `a650f21b5c2b3efcf633147db6afa726c5074073`
- Branch: `stage/deterministic-freeze-infrastructure-001`
- Scope: deterministic external freeze primitive + focused hard tests + Stage evidence only.
- Canonical identity: immutable Git blob bytes of the exact 40-hex candidate commit; checkout CRLF/LF materialization is not candidate identity.
- Runtime/Core/schema/tool/workflow mutation: zero.

## Hard behavioral evidence
- `py_compile`: PASS.
- Final Git-native hard suite: 20 executed; 20 PASS; 0 FAIL; 0 SKIP.
- Same Git commit across time, different absolute paths, and LF/CRLF checkout materialization: byte-identical freeze PASS.
- Dirty worktree and candidate SHA/HEAD mismatch: fail-closed PASS.
- Git symlink mode `120000` and gitlink/non-regular entry: fail-closed PASS without OS symlink privilege.
- Portable Unicode/case-fold path collision: fail-closed PASS.
- Output inside candidate root before parent creation: fail-closed PASS.
- Output lock/concurrent writer, existing output pair, and junction/reparse output ancestor: fail-closed PASS.
- Sidecar failure and post-write candidate change: both freeze artifacts rollback; PASS.
- Sidecar SHA-256 equals exact canonical manifest bytes: PASS.
- Volatile/path metadata, ISO wall-clock values, and NaN/Infinity: fail-closed PASS.
- Candidate-local legacy manifests remain excluded from legacy governed-tree identity but included in the separate freeze-surface identity: PASS.
- Tracked transient exclusions remain deterministic on both hash surfaces: PASS.
- `git diff --check`: PASS.

## Scope / security / baseline preservation
- Modified scope remains confined to `governance/deterministic-freeze/` and `evidence/deterministic-freeze-infrastructure-001/`.
- Protected-path diff against baseline (`accepted`, `workspace`, `runtime`, `.cursor`, `project-sources`): NONE.
- Credential-word scan found only documentation/control identifiers (`secret-pattern`, metadata `token` variable); no credential value or private operational data identified.
- `gitleaks`: unavailable; not claimed PASS.
- Remote `origin/main` verified unchanged at `a650f21b5c2b3efcf633147db6afa726c5074073`.

## Parallel read-only adversarial evidence
- Codex `gpt-5.6-terra`, reasoning `ultra`, sandbox `read-only`, approval `never` was invoked as a non-final adversarial investigator.
- Tool-policy/provider reconnect failures prevented an accountable advisory disposition; no candidate mutation occurred and no final-review attempt was consumed.
- Deterministic hard tests and repository evidence therefore remain the acceptance evidence before freeze.

## Remaining closure gates
Create the exact final candidate commit, prove external freeze byte identity from two clean worktrees of that exact SHA, push and verify remote SHA, then run exactly one independent final read-only review on the frozen pushed SHA.
