# STAGE CONTRACT — IRAN-LEGAL-SEMANTIC-EVIDENCE-GRAPH-V2-001

Mode: Apply
Attempt: Original
Baseline: `2314cd82e487ec8ce475283549227fcf2474c7cf`
Architecture: B — incremental semantic graph on frozen Source Handle boundary.

## One blocker
Claims are not yet forced to trace through legal elements, facts, evidence/counterevidence, immutable document anchors and authority provenance. Existing completeness can therefore pass without a claim-level semantic proof graph.

## Objective
Require every registered claim to have an explicit semantic graph: Claim → Element → Fact → Evidence/Counterevidence and Element → Authority. Unsupported or unresolved elements remain valid completeness states but cannot be represented as proven.
## Invariants
- Graph is bound to exact `plan_hash` and exact `claim_registry` inventory.
- Every claim has >=1 legal element; every element has >=1 fact and >=1 authority.
- `SATISFIED/PARTIALLY_SUPPORTED` facts/elements require evidence; unsupported/unresolved states are explicit, not silent omissions.
- CASE_TEXT anchors use exact UTF-8 byte offsets and SHA-256.
- LOCAL_SNAPSHOT_UNIT evidence must bind an exact relevant content-unit assessment already accepted by local preflight.
- ARCHIVED_DOCUMENT evidence requires exact archive preflight read hashes.
- Local-source authority accepts only a Director-issued Source Handle span token verified against the selected coverage/workflow packet.
- Local Project Sources/Legal Core authority can never establish `VERIFIED_CURRENT`; current official law remains a separate live/currentness gate.
- Reuse of one immutable evidence anchor across multiple claim directions requires an explicit exact claim-set declaration.
- Orphan facts/evidence/authorities, unknown IDs, duplicate IDs, malformed lists/records and extra/missing graph edges fail closed.
- No mutation of Protected Legal Core, coverage/workflow registries or Project Sources.

## Acceptance
- Prior suite remains green plus focused positive/adversarial semantic V2 regressions.
- Negative tests cover omitted claim/element/fact/authority, malformed IDs, forged CASE_TEXT span, unreviewed local unit, unread archived evidence, forged/replayed Source Handle span, false currentness, cross-claim anchor reuse, orphan nodes and missing/extra edges.
- Five consecutive full-suite passes and real PowerShell runner positive/adversarial E2E.
- Compile/diff/protected/security checks pass.
- One independent exact-candidate read-only reviewer PASSes before freeze.

Rollback: revert Stage commit to `2314cd8...`; no schema/data/deployment migration.
Stop: material reviewer FAIL permits at most one Corrective Successor; no third attempt.
