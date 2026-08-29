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

## CS1 corrective evidence
- Original exact candidate `f1979b1390993b1e627f9a53931a62256479520c`: final-tree `5/5 × 239/239 PASS`; exact-candidate `5/5 × 239/239 PASS`; local SHA = remote SHA.
- External Codex review infrastructure produced no substantive verdict because usage limit interrupted review; Claude OAuth was revoked and Cursor usage limit blocked fallback. These infrastructure failures consumed no review attempt.
- Tool-free exact-diff fallback reproduced a material TOCTOU: Matter directory swapped to a junction after path validation caused four files to be written outside the Vault before `MATTER_DIRECTORY_REPARSE_POINT` stopped the transaction. Original = FAIL.
- CS1 original exploit replay: swap blocked by Windows handle sharing; external file count `0`.
- CS1 Matter-directory race regression: PASS.
- CS1 Proceeding-directory race regression: PASS.
- CS1 `.matter-plans` race regression: PASS.
- CS1 adversarial Matter Durable Trust suite: `7/7 PASS`.
- CS1 focused Matter + Ingest suite: `49/49 PASS`.
- CS1 full Director suite: `242/242 PASS`.
- CS1 Python compile: PASS.
- CS1 `git diff --check`: PASS before final evidence freeze.

CS1 final-tree/exact-candidate repeated-run results and candidate SHA are recorded after this evidence-bearing tree is frozen.
