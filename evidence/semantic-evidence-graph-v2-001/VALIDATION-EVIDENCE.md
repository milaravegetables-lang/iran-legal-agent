# VALIDATION EVIDENCE — IRAN-LEGAL-SEMANTIC-EVIDENCE-GRAPH-V2-001

Mode: Apply
Attempt: Original
Baseline: `2314cd82e487ec8ce475283549227fcf2474c7cf`

## Implemented semantic boundary
- Every `claim_registry` claim must have one or more legal elements.
- Every element must trace to facts and authority; facts trace to support/counterevidence where their status requires it.
- Explicit `UNSUPPORTED` / `UNRESOLVED` states are valid completeness outcomes and are not converted into proof.
- CASE_TEXT uses exact UTF-8 byte offsets/SHA; local snapshot units and archived documents must already satisfy exact local-preflight bindings.
- Local legal-source authority accepts only a verified Source Handle span token in the selected packet and remains `PENDING_CURRENT_VERIFICATION`.
## Deterministic / adversarial checks
- Full Director suite: `105/105 PASS`.
- Five consecutive full-suite replays: `RUN1..RUN5=PASS`.
- Missing graph/claim/element/fact/authority: rejected.
- Malformed semantic IDs/lists: fail closed without crash.
- Forged CASE_TEXT span hash and forged Source Handle span: rejected.
- Local authority currentness promotion/raw source identity: rejected.
- Same immutable evidence anchor across claim directions requires exact reuse declaration; stale/narrowed declaration is rejected.
- Orphan evidence and missing/extra semantic edges: rejected.
- Unreviewed local unit and unread archived-document evidence: rejected.
- `SATISFIED` is rejected without current official authority.
- Explicit unsupported claim path: PASS when graph/evidence/edges are internally consistent.
## Behavioral runner evidence
`run-director.ps1` raw UTF-8 JSON path:
- positive bilateral graph: PASS;
- missing claim trace: REJECTED;
- forged source span: REJECTED;
- cross-claim reuse bypass: REJECTED;
- explicit unsupported main claim: PASS.
Marker: `SEMANTIC_V2_RUNNER_E2E_PASS=True`.

## Integrity / limits
Compile PASS; `git diff --check` PASS; protected surfaces zero diff; secret scan `0`; network/provider scan `0`. `gitleaks` unavailable, so no PASS is claimed. Evidence E2+E3 only; no live official-law/currentness acceptance is claimed.

Rollback: revert Stage commit to exact baseline `2314cd82e487ec8ce475283549227fcf2474c7cf`; no schema/data/deployment migration.
Review gate: one independent exact-candidate read-only review is required before PASS/freeze.
