# STAGE CONTRACT — IRAN-LEGAL-EXECUTION-CIVIL-001

Mode: Apply
Attempt: Original
Parent objective: Iran Legal Agent continuous specialist roadmap.
Baseline: `7cb379113847b358b93d46bc3de27dd17bab87de`
Baseline tree: `695aff47afefffb2e2823522374a5cafc21592fe`

## One highest-priority blocker
`EN-001` and enforcement workflows exist, but the ChatGPT Director has no deterministic Civil Enforcement specialist contract that forces the full execution lifecycle to be screened and traceably bound to the accepted Case Graph + Semantic Evidence Graph.

## Objective / invariant
Add one bounded Civil Enforcement validation seam. When `EN-001` is `APPLICABLE` or `UNCERTAIN`, `WF-ENFORCEMENT-PREFLIGHT` must also be selected and a complete `civil_enforcement` record must screen every required topic. Every active topic must bind to exact existing Claim IDs and to reachable Semantic V2 Fact/Evidence/Authority IDs. The local Director validates structure/provenance only and never decides substantive law.

## In scope
- new deterministic `civil_enforcement.py` contract/validator;
- expose its contract in `case_review_plan`;
- invoke it from `analysis_validate`;
- focused positive, boundary, adversarial and non-activation tests;
- Stage evidence.

## Out of scope / prohibited
- Protected Legal Core or canonical Coverage/Workflow Registry mutation;
- Project Source mutation;
- current official-law implementation or promotion;
- runtime model/provider/network dependency;
- private case data;
- criminal enforcement, labor, social security, armed-forces insurance, deployment.

## Currentness boundary
This Stage permits only `PENDING_OFFICIAL` for active Civil Enforcement topic records. `CURRENT_OFFICIAL_VERIFIED` is rejected because the later Current Official Law / Currentness Gate has not run.

## Acceptance
Focused Civil Enforcement tests PASS; full prior suite PASS; five consecutive full-suite runs PASS; real `run-director.ps1` E2E positive PASS plus missing-topic/unbound-ID/current-law-promotion attacks REJECTED; compile PASS; `git diff --check` PASS; Protected Legal Core / Project Sources / canonical Workflow Registry diff=0; private case data tracked=0; secret scan=0; runtime model/provider/network dependency=0; one independent read-only exact-candidate review PASS.

Rollback: revert/discard this Stage commit to exact baseline `7cb3791...`; no data/schema/deployment migration.
Stop conditions: material defect at review opens at most one Corrective Successor; no third attempt. PASS freezes this exact Stage and continuation moves to `EXECUTION_CRIMINAL`.
