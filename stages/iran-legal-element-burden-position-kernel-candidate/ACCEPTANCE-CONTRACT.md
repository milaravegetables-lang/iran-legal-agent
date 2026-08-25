# Acceptance Contract — Element / Burden / Position Kernel

## Gold invariants
1. `SUPPORTED` is possible only when authority/currentness gates pass and every applicable required element is `SUPPORTED`.
2. Caller-supplied computed fields such as element status, burden status, or position status are rejected; the kernel computes them.
3. A record or run that is unavailable in the requested case cannot satisfy support; cross-case references fail closed.
4. Missing required fact or evidence support yields `MISSING` / `NOT_SATISFIED`, never `SUPPORTED`.
5. A governed inference reference may be considered as an inference dependency, but inference alone never satisfies an element's fact/evidence burden.
6. An unresolved contradiction disputes the targeted element; it does not prove falsity, liability, guilt, or the opposing position.
7. A counterposition becomes `SUPPORTED` only from case-scoped evidence; inference-only counterpositions remain `INFERENCE_ONLY`.
8. A supported counterposition disputes each targeted element and prevents full position support.
9. When currentness is required, the position is blocked unless current authority, current source snapshot, and affirmative Citator state are all present.
10. Empty rule provenance/authority or an empty applicable element set blocks the position.
11. Every assessment creates a case-scoped run and sanitized audit event; controlled exceptions update the run to `FAILED_CLOSED`.
12. Kernel audit details contain categorical status/codes/counts and `external_action=false`, not raw document/evidence text or private reasoning.
13. `position_assess` is a reconciliation-boundary operation only; the frozen 58-tool runtime registry is unchanged.
14. The kernel makes 0 model-provider calls and 0 external legal/network actions.
15. The preserved runtime subtree remains byte-identical at `8d0c9a17a8e67eb4d4d868d2237be0456670b031a68489048323f73f92da14fc` / 256 governed files.

## Required focused evidence
The focused suite must include and pass: full-support positive path; missing evidence; unresolved contradiction; supported counterposition; cross-case rejection; computed-status injection rejection; inference-only insufficiency; currentness gate; empty rule; empty element set; bounded runtime-entry integration.

## Required regression evidence
- Full preserved runtime suite must pass with only pre-existing documented skips.
- Full reconciliation suite must pass with zero failures/errors.
- Canonical governed-tree count/hash must match the final manifest after all candidate files are complete.
- The runtime subtree count/hash must remain exactly 256 / `8d0c9a17...14fc`.
- No `formal_reasoning` package or failed-donor fixture subtree may appear in the candidate.
- No secret/private-data/database/cache artifact may be introduced by this Stage.

## Freeze and review gate
All mutation ends before freeze. The frozen candidate is bound by exact governed hash/count and Git commit. No candidate byte may change after freeze. Exactly one independent read-only reviewer must review that exact candidate; the authoring executor cannot satisfy this gate.

## Release semantics
A focused or regression test is `PASS` only when executed with exit code 0. Unrun required checks are not Pass. This Stage does not claim active Cursor workspace/live legal acceptance; promotion is a distinct owner-authorized Stage.
