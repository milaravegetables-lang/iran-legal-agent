# STAGE CONTRACT — IRAN-LEGAL-WORKFLOW-REGISTRY-BINDING-001

Mode: Apply
Stage family: IRAN-LEGAL-WORKFLOW-REGISTRY-BINDING-001
Attempt: Original
Baseline commit: ea517e887c0e39390205eb28140fb92e45cd986c

## Single blocker
`workspace/runtime/workflow-evidence-map.json` claims `registry_parity=false` and exposes five legacy evidence records while the operational Director is bound to a frozen 48-workflow registry, leaving two inconsistent workflow truths.

## Scope / prohibitions
Allowed mutation: replace the workspace evidence map with an exact binding manifest to the canonical 48-workflow registry, add a deterministic binding regression, and Stage evidence.
Prohibited: edit the canonical workflow registry, Legal Core semantics, Director routing logic, Project Sources, archive data, model/provider behavior.

## Invariants / acceptance
- Canonical registry remains the protected Legal Core file; no duplicate workflow registry becomes authoritative.
- Binding includes repo-relative path, exact SHA-256, schema version and count 48.
- Legacy five-record evidence remains provenance only and cannot be used for routing.
- If canonical registry is unavailable or mismatched, workspace-only execution fails closed instead of reconstructing workflows.
- Binding regression verifies path, SHA, workflowCount, list count and unique WORKFLOW-ID values.

## Checks / rollback / stop
Checks: deterministic binding regression; existing 32 Director tests; canonical registry byte diff zero; exact diff scope; independent read-only review.
Rollback: revert Stage commit.
Stop: registry semantic diff, duplicate workflow authority, count/hash mismatch, or reviewer FAIL.