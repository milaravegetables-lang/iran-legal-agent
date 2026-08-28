# STAGE CONTRACT — IRAN-LEGAL-WORKFLOW-REGISTRY-BINDING-001-CS1

Mode: Apply
Stage family: IRAN-LEGAL-WORKFLOW-REGISTRY-BINDING-001
Attempt: Corrective Successor
Original failed commit: 720d0fa3ec0ffe7f1c2a23b182a99ca712706a3d
Baseline parent: ea517e887c0e39390205eb28140fb92e45cd986c

## Single blocker
The Original binding trusted the manifest-supplied canonical path and declared fail-closed behavior without enforcing it in Director startup.

## Scope
Allowed: hard-bind canonical workflow path/SHA/count/schema in deterministic Director validation; make startup fail closed; strengthen binding regression; CS1 evidence.
Prohibited: canonical registry semantics, Legal Core contents, workflow IDs, Project Sources, archive data, model/provider behavior.

## Acceptance
- Canonical path is a code constant, not manifest-controlled.
- Canonical SHA is a code constant and exact-match required.
- Director startup rejects path/SHA/schema/count/duplicate-ID mismatch.
- Workspace map remains provenance/binding only.
- Existing 32 Director regressions remain PASS.
- Negative mutations prove operational fail-closed behavior.

Rollback: return to accepted parent `ea517e8...`.
Stop: protected registry diff, any third attempt, or independent reviewer FAIL.