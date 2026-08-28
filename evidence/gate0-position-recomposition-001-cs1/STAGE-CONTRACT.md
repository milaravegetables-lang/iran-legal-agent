# Corrective Successor Contract — IRAN-LEGAL-GATE0-POSITION-RECOMPOSITION-001

Attempt: Corrective Successor
Mode: Apply
Parent: b759e8a2c43b22936056bf280256854919f4ca59
Original failure evidence: inherited Routing `RECONCILIATION-MANIFEST.json` identity is stale after otherwise-valid six-file Position recomposition.

## One blocker
Full reconciliation cannot pass while the candidate manifest truthfully describes the old 287-file Routing tree. The semantic Position bytes themselves passed 11/11 focused tests and introduced no other observed regression.

## Corrective scope
- Recreate the same isolated candidate from exact accepted Routing bytes.
- Reapply the same exact six donor blobs from failed donor 997cc5b; their SHA-256 values must remain unchanged from Original.
- Modify exactly one additional derived metadata file: candidate-root `RECONCILIATION-MANIFEST.json`.
- Recompute `CANDIDATE.tree_sha256` and `file_count` from the candidate governed-tree algorithm.
- Update manifest stage/candidate identity truthfully for this recomposition. `generated_at` must be deterministic and fixed to the accepted parent commit timestamp; no time-dependent builder is introduced.
- No `build_manifest.py` copy or new manifest builder.

## Prohibited
No semantic code/test changes relative to Original six-file bundle; no runtime/schema/tool/workflow/model/adapter/main/Case Memory mutation; no failed-branch merge/cherry-pick; no third attempt.

## Acceptance
- Semantic six-file SHA-256 tuple equals Original exactly.
- Only candidate manifest is the seventh baseline delta.
- Manifest self-check passes exact tree hash/count and counting rule.
- Focused Position 11/11 PASS.
- Full reconciliation 154/154 PASS.
- Full runtime suite PASS with only pre-existing documented live-evidence skips.
- Runtime subtree byte-identical to accepted baseline.
- No formal_reasoning, failed manifest builder, secret/private-data/cache/database contamination.
- Commit exact candidate; hermetic verifier PASS on exact commit with no Git/object-store side effects; remote branch exact SHA.
- Exactly one independent authenticated read-only final review. Any material defect ends the family.

Rollback: abandon/revert CS1 branch; main remains b759e8a2 until PASS and separate promotion decision.
