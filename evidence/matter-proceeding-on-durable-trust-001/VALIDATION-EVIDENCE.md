# Validation Evidence — Matter/Proceeding on Durable Trust

- Stage: `IRAN-LEGAL-MATTER-PROCEEDING-ON-DURABLE-TRUST-001`
- Baseline: `991c471ae413609f2f6c7ceab9f202a127098c24`
- Authority: Owner authorized continuous Matter → Roadmap execution.
- Data boundary: synthetic tests only; Private Case Vault excluded from Git mutation.

## Behavioral evidence
- Prior Matter orphan-crash defect regression: PASS.
- Trigger-document SHA tamper regression: PASS.
- CURRENT_DOCUMENT resolved-context mismatch regression: PASS.
- Matter projection tamper vs durable authority regression: PASS.
- Matter + Ingest focused suite: `46/46 PASS`.
- Durable/Trust compatibility fixtures under mandatory topology: `34/34 PASS`.
- Full Director suite after compatibility updates: `239/239 PASS`.

## Static/scope evidence
- Python compile: PASS.
- `git diff --check`: PASS before evidence finalization.
- Criminal implementation mutation count: 0.
- Protected/Private path mutation count: 0.
- Runtime network/model dependency additions: 0.
- `gitleaks`: unavailable; no PASS claim.

## Design disposition
- DurableMutation journal is authoritative transaction intent.
- Matter transaction JSON is a validated projection/diagnostic surface, not independent authority.
- Resolved current-document identity is bound only when the topology actually references CURRENT_DOCUMENT.
- Historical committed pre-topology receipts remain replay-compatible through the accepted trust policy.

Final-tree and exact-candidate repeated-run gates are recorded by the release workflow after this evidence-bearing tree is frozen.
