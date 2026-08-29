# VALIDATION EVIDENCE — IRAN-LEGAL-EXECUTION-CIVIL-001 CS1

Mode: Apply
Attempt: Corrective Successor
Exact baseline: `b24758645da79f4ef83d6142b762f82e31bfe20f`.
Architecture: bounded repair of the Civil specialist validation seam; Semantic V2 and Protected Legal Core are preserved.

## Reviewer defect addressed
Original allowed topic Fact/Evidence/Authority binding from any Semantic Element reachable under the topic Claim. CS1 requires topic-owned Elements. Each active topic has non-empty exact `element_ids`; each Element must be registered under a topic Claim, carry the exact `specialist_topic`, and be exclusive to that Civil topic. Fact/Evidence/Authority reachability starts from those Elements only.

## Focused evidence
- Civil tests after final test-fixture correction: `27/27 PASS`.
- Dedicated topic-element positive integration: PASS.
- Missing/unknown/cross-Claim Element: REJECTED.
- Cross-topic Element reuse: REJECTED.
- Element `specialist_topic` mismatch: REJECTED.
- Same-Claim but wrong-topic Fact/Evidence/Authority: REJECTED.
- `NOT_APPLICABLE` retaining an Element: REJECTED.
- Original reviewer attack (one generic Element/Fact/Evidence/Authority reused for all 21 topics): REJECTED.
- Current-official promotion before currentness gate remains REJECTED.

## Test-history note
The first 12-test CS1 focused invocation produced 11 PASS and one assertion-only test failure: the test incorrectly expected both `LIST_REQUIRED` and `EMPTY` when `element_ids` was absent. No validator defect was observed. The assertion was corrected before freeze, after which the full Civil set passed 27/27.

## Regression / Runner evidence
- Full Director suite: `107/107 PASS`.
- Five consecutive final full-suite runs: each `107/107 PASS` (RUN1..RUN5 exit 0).
- Real `run-director.ps1` positive E2E: exit 0, `complete=true`, `error_count=0`.
- Real Runner generic-reuse attack: `complete=false`; topic-marker and cross-topic-reuse errors emitted.
- Real Runner same-Claim wrong-topic Fact: `complete=false`; exact unreachable Fact error emitted.
- Real Runner current-law promotion: `complete=false`; exact promotion-forbidden error emitted.
- One earlier `cmd.exe` harness attempt failed before Runner execution because of command-line quoting and produced no output; it is not candidate evidence. Binary-stdin subprocess invocation then exercised the actual Runner successfully.
- Compile of Civil/Director/Semantic modules: PASS.
- Prior Semantic V2 adversarial tests remain included in the 107-test full suite and PASS.

## Pre-freeze scope / integrity
- Current mutation surface is limited to Civil validator, Director test file, and this CS1 Stage evidence directory.
- `git diff --check`: PASS before Stage-evidence creation; must be repeated after evidence creation and again on exact candidate.
- Protected Legal Core and Project Sources are outside the mutation surface.
- `gitleaks`: unavailable; no PASS claim.
- Independent exact-candidate review: PENDING until commit/tree freeze.
- Deployment: NOT PERFORMED by this Stage.
