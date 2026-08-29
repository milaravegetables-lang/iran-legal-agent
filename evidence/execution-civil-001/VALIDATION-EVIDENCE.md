# VALIDATION EVIDENCE — IRAN-LEGAL-EXECUTION-CIVIL-001

Mode: Apply
Attempt: Original
Baseline: `7cb379113847b358b93d46bc3de27dd17bab87de`
Relevant boundary maturity: `T2 bounded` — Case Graph, Semantic V2, Coverage/Workflow registries, Source Handles and deterministic validation are already established; the missing capability was a bounded specialist validation seam.
Architecture choice: preserve existing Director and add one isolated specialist module; no Protected Legal Core or canonical registry redesign.
Applicable NFRs: correctness/fail-closed completeness, provenance/data integrity, privacy/locality, compatibility with prior Director protocol, deterministic operation, rollback by commit.

## Civil Enforcement contract
Activation: `EN-001` = `APPLICABLE` or `UNCERTAIN`.
Required workflow: `WF-ENFORCEMENT-PREFLIGHT`.
Required lifecycle topics: enforceable title/judgment; finality/enforceability; writ/service; execution unit/route; creditor/debtor identity; enforceable obligation; voluntary performance/payment state; asset discovery; accounts/wages/receivables; seizure/attachment; exempt assets; third-party rights; priority/security; valuation/appraisal; auction/sale; execution objections; stay/suspension; collectability; enforcement barriers; insolvency/installment interaction; closure/completion.
Every active topic binds to exact profile Claim IDs and reachable Semantic V2 Fact/Evidence/Authority IDs. Foundational topics cannot be silently `NOT_APPLICABLE`. Pending topics require a blocking gap.
Currentness is deliberately fail-closed: active topic state is only `PENDING_OFFICIAL`; this Stage rejects `CURRENT_OFFICIAL_VERIFIED`.

## Focused / adversarial evidence
- Focused Civil Enforcement integration suite: `16/16 PASS`.
- Missing specialist profile: REJECTED.
- Missing required preflight workflow: REJECTED.
- Missing lifecycle topic / extra invented topic: REJECTED.
- `CURRENT_OFFICIAL_VERIFIED` promotion before official-current-law gate: REJECTED.
- Unknown semantic Evidence ID: REJECTED.
- Existing but claim-unreachable Fact ID: REJECTED.
- Foundational topic marked `NOT_APPLICABLE`: REJECTED.
- Pending topic without explicit blocking gap: REJECTED.
- `NOT_APPLICABLE` topic retaining semantic bindings: REJECTED.
- Profile present while `EN-001` is inactive: REJECTED.
- Incomplete proceeding/party bindings: REJECTED.
- Duplicate profile Claim ID: REJECTED.

## Regression / runner evidence
- Full Director suite: `134/134 PASS`.
- Five consecutive full-suite runs: `RUN1..RUN5=PASS`.
- Real `run-director.ps1` E2E: `EXECUTION_CIVIL_RUNNER_E2E_PASS=True`.
- E2E positive: PASS.
- E2E missing topic: REJECTED.
- E2E current-law promotion: REJECTED.
- E2E claim-unreachable semantic ID: REJECTED.
- E2E incomplete proceeding binding: REJECTED.
- Compile: PASS.
- `git diff --check`: PASS.

## Integrity / scope evidence
- Protected Legal Core diff: `0`.
- Project Sources diff: `0`.
- Canonical Workflow Registry diff: `0`.
- Private case data tracked by this Stage: `0`.
- Secret-pattern hits in Stage files: `0`.
- Runtime model/provider/network dependency hits in changed production files: `0`.
- `gitleaks`: `UNAVAILABLE`; no gitleaks PASS is claimed.
- No deployment occurred.
- No current official-law, live asset, filing, seizure, auction, deadline, rate or portal behavior is claimed.

Independent exact-candidate review: PENDING until commit/tree freeze.
