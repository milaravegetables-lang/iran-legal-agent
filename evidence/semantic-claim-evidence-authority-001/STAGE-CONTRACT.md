# STAGE CONTRACT — IRAN-LEGAL-SEMANTIC-CLAIM-EVIDENCE-AUTHORITY-GRAPH-001

Mode: Apply
Baseline: `bc9c5052e209124c127a462abcb0d64d230e741a`
Target: Iran Legal ChatGPT Director integration only.

## Single blocker
Claims, evidence and source usage are structurally required but each material claim element is not yet deterministically traced through facts, evidence/counterevidence, exact anchors and governing authority/currentness.

## Objective
Require a typed semantic graph for every claim direction without conflating review completeness with evidentiary/legal strength.

## Scope
Allowed: new semantic-trace validator, orchestration binding, focused tests/evidence.
Prohibited: Protected Legal Core/registries, Project Sources, model/network runtime, archive mutation semantics, or current-law adapter implementation.

## Invariants
- Every claim has one or more explicit elements.
- Every element has explicit fact and authority routes, with an assessment state.
- Facts distinguish FACT/ALLEGATION/INFERENCE/NEGATIVE_FINDING and cannot silently masquerade as established.
- Evidence identifiers and support/contradiction directions are exact and anchored.
- Local evidence anchors bind the accepted Plan-bound retrieval/unit assessment.
- Authority records bind a proposition to exact source reference/hash/span or remain explicitly pending current verification.
- Cross-claim evidence reuse requires provenance/scope analysis.
- Required semantic edges are exact: missing, extra or disconnected relations fail closed.

Rollback: revert this Stage commit; accepted baseline and private archive remain untouched.
Stop: protected-surface mutation, semantic bypass, regression, or independent reviewer FAIL.
