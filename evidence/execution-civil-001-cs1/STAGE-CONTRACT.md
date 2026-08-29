# STAGE CONTRACT — IRAN-LEGAL-EXECUTION-CIVIL-001 CS1

Mode: Apply
Attempt: Corrective Successor
Baseline / failed Original candidate: `b24758645da79f4ef83d6142b762f82e31bfe20f`
Parent objective: Iran Legal Agent continuous specialist roadmap.

## One highest-priority blocker
Independent read-only review of Original found that Civil topic bindings were only Claim-reachable. One generic reachable Element/Fact/Evidence/Authority set could therefore satisfy all 21 specialist topics without proving topic-specific semantic analysis.

## Corrective scope
Preserve the Original Civil architecture and Semantic V2. Add only topic-scoped Element binding: each active topic requires exact registered `element_ids`; each referenced Element must belong to a topic Claim, carry `specialist_topic == topic_id`, and may not be reused by another active Civil topic. Fact/Evidence/Authority reachability is computed only from those topic Elements.

## Prohibited
No Protected Legal Core, Project Source, canonical Coverage/Workflow Registry, Semantic V2 protocol, private case data, model/provider/network, deployment, Criminal/Labor/Social-Security/Armed-Forces specialist, or current-official-law mutation.

## Acceptance
Dedicated-topic positive integration PASS; generic-one-Element-for-all-topics attack REJECTED; wrong-topic Fact/Evidence/Authority and cross-Claim Element REJECTED; mismatched `specialist_topic` and cross-topic Element reuse REJECTED; Original currentness/preflight/party/proceeding controls preserved; focused Civil suite PASS; full Director suite PASS five consecutive times; real `run-director.ps1` positive and adversarial E2E verified; compile/diff/scope/security checks PASS as actually run; exact commit/tree frozen; exactly one independent read-only CS1 review PASS.

Rollback: abandon/revert only this CS1 commit to exact Original `b247586...`; no migration or deployment rollback is required.
Stop conditions: any material independent-review defect exhausts this Stage family. No third attempt. PASS freezes Civil and continuation proceeds automatically to the next authorized roadmap Stage.
