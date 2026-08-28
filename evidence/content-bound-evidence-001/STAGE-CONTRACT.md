# STAGE CONTRACT — IRAN-LEGAL-CONTENT-BOUND-EVIDENCE-001

Mode: Apply
Baseline: `b75f938e39cd4e4009a364bbf06e838a83d71cc5`

## Single blocker
Prior evidence attempts could replay caller assessments across different retrievals/content with the same ordinal unit layout.

## Scope
Allowed: private Archive/INBOX immutable snapshots, recorded text retrieval, Plan/content-bound review units, validation/tests/evidence.
Prohibited: Protected Legal Core semantics/registries, Project Sources, network/model runtime, deleting/renaming/overwriting INBOX originals.

## Invariants
- Every INBOX file is captured; `_` names are not exempt.
- Analysis never binds directly to mutable live-file content.
- Text assessment key binds Plan hash + retrieval ID + unit ID + range + unit SHA-256.
- Every assessment must echo exact binding fields and cover every required unit.
- Cross-retrieval, cross-Plan, forged-hash/range, missing/unknown unit replays fail closed.
- PDF/binary evidence remains pending until specialized audit proves content coverage.
- Private case/evidence bytes remain outside Git.

## Acceptance
64/64 tests PASS five consecutive runs; raw UTF-8 PowerShell runner E2E PASS; adversarial replay/forgery/missing-unit tests PASS; protected surfaces zero diff; independent reviewer PASS.

Rollback: revert this Stage commit; preserve `%LOCALAPPDATA%\IranLegalProject\cases`.
Stop: reviewer FAIL, data-loss/hash ambiguity, protected-surface mutation, or replay bypass.
