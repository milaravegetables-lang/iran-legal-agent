# STAGE CONTRACT — IRAN-LEGAL-SEMANTIC-EVIDENCE-GRAPH-V2-001-CS1

Mode: Apply
Attempt: Corrective Successor
Baseline: `0f52889a8941a7b4be8448c1f671de096d4e306a`
Parent tree: `c1678f9e1874af52f6b9e2e82764b7c4c0492e69`

## One blocker
Independent review found that Element/Fact/Evidence/Authority node IDs were only constrained to non-empty strings, so internally-consistent malformed IDs could pass Semantic V2 validation.

## Objective / invariant
Preserve Semantic V2 behavior while making every semantic node identity canonical and fail-closed. Element=`S2-EL-*`, Fact=`S2-FT-*`, Evidence=`S2-EV-*`, Authority=`S2-AU-*`; canonical IDs are bounded printable ASCII, NFKC-stable, whitespace-free, and namespace-correct. Claim IDs remain exact references to the existing `claim_registry`.

## Scope / prohibitions
In scope: semantic identity validation and focused regression tests only. Out of scope: legal reasoning behavior, source-handle architecture, coverage/workflow registries, Protected Legal Core, Project Sources, private cases, deployment, runtime model/provider dependencies.

## Acceptance
Focused malformed-ID mutation suite PASS; full prior suite PASS; five consecutive full-suite PASS; real `run-director.ps1` E2E PASS; malformed-ID attacks rejected; prior source-span forgery/reuse-bypass/explicit-unsupported behavior preserved; compile and `git diff --check` PASS; protected surfaces/private data/secrets/runtime provider dependencies remain zero; one independent exact-candidate read-only review PASS.

Rollback: discard/revert the CS1 commit to exact Original `0f52889a...`; no schema/data/deployment migration.
Stop: this is the only Corrective Successor. Review FAIL exhausts this Stage family; no third patch.
