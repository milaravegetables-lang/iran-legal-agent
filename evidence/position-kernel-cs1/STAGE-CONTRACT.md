# Stage Contract — Position Kernel Corrective Successor 1

- Stage family: `IRAN-LEGAL-ELEMENT-BURDEN-POSITION-KERNEL-001`
- Attempt: `Corrective Successor 1`
- Mode: `Apply`
- Baseline commit: `2de1dcba78e2607e1c2a5fde00f7b8437da201da`
- Branch: `stage/element-burden-position-kernel-001-cs1`
- One blocker: frozen manifest tree hash is stale and the retained manifest builder still emits Routing-CS1 metadata.
- Selected option: A — preserve/repair freeze evidence only.

## Scope
- Repair `reconciliation/build_manifest.py` for the Position Kernel stage.
- Regenerate `RECONCILIATION-MANIFEST.json` from the governed tree.
- Record exact CS1 provenance and self-check evidence.

## Prohibitions
- No Position Kernel semantic/runtime logic change.
- No runtime subtree, schema, routing, tool registry, workflow registry, adapter, model, external action, deployment, or data migration change.
- No test weakening or acceptance-rule changes.

## Acceptance / rollback / stop
- Focused Position Kernel: 11/11 PASS.
- Reconciliation: 154/154 PASS; full runtime regression PASS.
- Runtime remains 256 files / `8d0c9a17a8e67eb4d4d868d2237be0456670b031a68489048323f73f92da14fc`.
- Candidate manifest count/hash self-check PASS; exactly one independent read-only Codex review.
- Rollback: abandon or normal-revert this CS1 branch; no force-push.
- Stop on any runtime drift, new semantic defect, scope expansion, failed required check, or material independent-review defect. No third attempt.
