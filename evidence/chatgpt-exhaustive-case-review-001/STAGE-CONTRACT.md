# Stage Contract — IRAN-LEGAL-CHATGPT-EXHAUSTIVE-CASE-REVIEW-001

Attempt: Original
Mode: Apply
Repository: milaravegetables-lang/iran-legal-agent
Exact parent: 51ec4e84203d943d3a5027433e3712a87ad6a7d0
Owner intent: ChatGPT is the legal reasoning brain. The local agent/director must not replace ChatGPT with Cursor/Codex/Claude/OpenCode. It must force exhaustive, source-aware, multi-domain review and reject incomplete analysis.

## One blocker
The current local-agent design can treat provider exit-0 as success and the deterministic Router can collapse multi-domain cases to one dominant workflow. There is no mandatory ChatGPT-facing completeness protocol that screens every legal coverage domain and validates that every applicable/uncertain angle was addressed before final answer.

## Selected architecture
Option A preserve/repair exhausted provider-agent family: rejected. Option B incremental provider router changes: rejected. Option C bounded replacement of only the local orchestration surface with a deterministic ChatGPT Director: selected. Existing Legal Core, Sources, Runtime, Position Kernel and protected candidate are preserved byte-identically.

## Scope
Create a deterministic ChatGPT-facing local director with: `case_review_plan`, `source_packet`, and `analysis_validate`. It must load the exact 80 coverage records and 48 workflow records, require explicit screening of all coverage IDs, generate universal legal-analysis lenses, bind relevant Project Source paths/known gaps, and validate a structured ChatGPT analysis before final presentation.

## Prohibited
No AI/model/provider invocation. No network access. No mutation of Project Sources, Skill Core, Runtime, Position Kernel, schemas, workflow registry, coverage registry or main. No filing, messaging, payment, deployment or external action. No invented legal authority. No hidden auto-completion of missing analysis.

## Invariants
ChatGPT owns reasoning. Local Director owns completeness/state validation only. Every one of 80 coverage records receives one disposition: APPLICABLE, UNCERTAIN, or NOT_APPLICABLE with reason. Every APPLICABLE/UNCERTAIN record carries its official Source/reference list and known gaps. Universal lenses are always present. `analysis_validate` fails closed if any required lens, coverage disposition, counter-position, burden/evidence, procedural/jurisdiction, remedy, currentness, source-gap or blocker field is missing.

## NFR / complexity budget
Deterministic local execution; no network; UTF-8 exact; target plan generation <2s on local machine; validation <2s; 0 provider calls; bounded implementation: one Python director, one PowerShell launcher, one contract/readme, one focused test file plus evidence.

## Acceptance
Exact parent identity; protected surfaces diff=0; registries read from candidate and counts exactly 80/48; tests cover simple and multi-domain cases; plan includes all 80 coverage IDs and universal lenses; source packet resolves source paths and gaps; deliberately incomplete ChatGPT analysis is rejected; complete synthetic analysis is accepted; Unicode Persian survives exactly; no secrets/control chars; one independent read-only final review on exact frozen commit.

## Rollback / stop
Abandon branch/worktree or normal revert. Stop on any protected-surface drift, registry mutation, provider/network dependency, non-determinism, missing coverage record, validator false-acceptance, or material reviewer defect. Original plus at most one Corrective Successor; no third attempt.

## Reviewer / next owner decision
Exactly one independent read-only reviewer that did not author mutation. PASS freezes the Stage and does not auto-start source-adapter work. Owner decides later whether to promote/bind and whether to add official-source adapters.
