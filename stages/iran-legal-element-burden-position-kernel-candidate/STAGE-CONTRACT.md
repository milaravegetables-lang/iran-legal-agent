# Stage Contract — Element / Burden / Position Kernel

- Stage family: `IRAN-LEGAL-ELEMENT-BURDEN-POSITION-KERNEL-001`
- Attempt: `Original`
- Mode: `Apply`
- Owner authority: user explicitly requested continued implementation and GitHub checkpointing.
- Repository: `milaravegetables-lang/iran-legal-agent`
- Branch: `stage/element-burden-position-kernel-001`
- Accepted input baseline: Routing CS1 `2fc1662d928c5d248025ea409a9e135da8251b2556808188f625bd5f0d43cd13` / 287 governed files.
- Preserved runtime: `8d0c9a17a8e67eb4d4d868d2237be0456670b031a68489048323f73f92da14fc` / 256 governed files.
- Failed donor: Formal Reasoning CS1 `a7c6daeff352b16a9862d065e6c9bc0fa38e295c25a99844be9ed49f682ca51a` / 305 governed files; read-only donor only.

## One highest-priority blocker
The accepted Routing CS1 baseline has no deterministic, auditable element/burden/position assessment kernel; the prior Formal Reasoning family cannot be promoted because its candidate failed governance closure.

## Objective and invariant
Add a bounded deterministic kernel that evaluates a legal position only from case-scoped authority, facts, evidence, governed inference references, contradictions, counterpositions, and burden state. Caller-supplied computed status must never control the result.

## Scope
- Reconciliation-layer `position_kernel` only.
- One bounded `position_assess` operation in the existing reconciliation runtime entry boundary.
- Focused positive, negative, adversarial, cross-case, currentness, and integration tests.
- Stage, donor-disposition, acceptance, manifest, and freeze evidence.

## Explicit prohibitions
- No mutation of the accepted Routing CS1 source directory.
- No mutation of the preserved 256-file runtime subtree beyond byte-identical copying into the isolated candidate.
- No change to the frozen 58-tool registry or workflow registry.
- No schema migration, external legal action, filing, deployment, active-agent promotion, official-source live activation, or model-provider activation.
- No promotion or code-copy adoption of the failed Formal Reasoning candidate.
- No force push, destructive reset, or overwrite of unrelated user-owned changes.

## Architecture decision
- A — preserve/repair only: rejected; Routing CS1 has no position kernel to repair.
- B — incremental reconciliation layer: **selected**; adds the smallest deterministic kernel while preserving runtime and interfaces.
- C — bounded replacement: rejected; would expand mutation surface and rollback risk without evidence of need.

## Complexity budget
- Maximum 4 new production Python modules in `position_kernel`.
- Maximum 1 new bounded reconciliation operation: `position_assess`.
- 0 new runtime tool contracts; 0 migrations; 0 external adapters; 0 model calls.
- No generalized theorem prover, probabilistic scorer, free-form chain-of-thought store, or hidden legal conclusion generator.

## Applicable NFRs
- Determinism: identical persisted case state + request yields the same categorical position/element/burden states; IDs/audit timestamps are excluded from semantic equality.
- Isolation: 0 accepted cross-case record or run references.
- External effects: 0 network/legal/external actions per kernel assessment.
- Model dependency: 0 model-provider calls per kernel assessment.
- Runtime preservation: exact runtime hash `8d0c9a17...14fc`, 256 governed files.

## Acceptance and evidence
- E2: compile/static identity, governed tree/count, runtime preservation, contamination checks.
- E3: focused kernel tests, full runtime regression, full reconciliation regression, bounded runtime-entry behavior.
- `SUPPORTED` requires every applicable required element to be supported after authority/currentness, contradiction, and counterposition gates.
- Every assessment creates a case-scoped run and sanitized audit event; controlled failure records `FAILED_CLOSED`.
- Manifest count/hash must equal the canonical governed-tree calculation after all candidate files are final.
- Exactly one independent read-only review is required after freeze; the mutation author is ineligible as reviewer.

## Checks
`py_compile`; focused `test_position_kernel`; runtime unittest discovery; reconciliation unittest discovery; governed-tree hash/count; runtime subtree hash/count; git diff/scope review; secret/contamination scan; frozen-candidate independent review.

## Rollback / recovery
The accepted baseline and `main` are not mutated by this Stage. Rollback is branch abandonment or a normal Git revert of Stage commits; force-push is prohibited. No production/data migration rollback is required because this Stage has no deployment or schema mutation.

## Stop conditions
Stop on baseline identity drift, runtime hash drift, unauthorized surface expansion, secret/private-data contamination, failed required test, missing candidate identity, or a material independent-review defect. A material review defect may open at most one Corrective Successor; no third attempt.

## Maturity
Current candidate target: `T3` — behaviorally validated deterministic subsystem candidate, not live-promoted. E4 active-workspace acceptance is outside this Stage.

## Owner-controlled next decision
After frozen-candidate independent review: owner decides whether to open a distinct promotion/binding Stage. PASS here must not auto-start promotion.
