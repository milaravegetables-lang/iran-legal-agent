# STAGE CONTRACT — IRAN-LEGAL-CONTENT-BOUND-EVIDENCE-001-CS1

Mode: Apply
Original candidate: `653935c3211f30b1720fad0d5e18d305d87e2901`
Corrective baseline: exact Original candidate above.

## Single blocker
Independent review found a fail-open type-confusion path: all required assessment keys could be present while a required assessment value was non-dict, causing the validator to `continue` without a material error.

## Scope
Allowed: one corrective validation mutation plus focused regression/evidence.
Prohibited: Protected Legal Core, Coverage/Workflow registries, Project Sources, network/model runtime, archive storage semantics, or a third attempt in this Stage family.

## Invariants
- Every required content-bound assessment key has exactly one dictionary-shaped assessment record.
- `null`, string, list, number, or boolean values fail closed.
- Existing Plan/retrieval/unit hash/range binding remains unchanged.
- Existing missing/extra/replay/forgery/PDF/stale-plan controls remain unchanged.
- Private case/evidence data stay outside Git.

Rollback: revert this corrective commit; preserve `%LOCALAPPDATA%\IranLegalProject\cases`.
Stop: any protected-surface mutation, regression, reviewer FAIL, or evidence ambiguity.
