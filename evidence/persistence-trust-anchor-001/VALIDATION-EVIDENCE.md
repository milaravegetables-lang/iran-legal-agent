# Validation Evidence — Persistence Trust Anchor 001

Stage family: `IRAN-LEGAL-PERSISTENCE-TRUST-ANCHOR-001`
Mode: Apply
Attempt: Original
Baseline/reference: `b69b22a8f519b437d04cd1af278dc22f3084e290`
Maturity: T2 → T3
Complexity: High

## E1 artifacts
- Added `integration/chatgpt-director/persistence_trust_anchor.py`.
- Modified durable operation anchoring in `durable_mutation.py`.
- Modified categorized committed-replay classification in `case_archive.py`.
- Added synthetic trust-anchor regression tests only.

## E2 static evidence observed
- `py_compile`: PASS.
- `git diff --check`: PASS.
- Runtime model/network import hits in changed runtime files: 0.
- Limited secret-pattern hits in changed runtime files: 0.
- `gitleaks`: unavailable; no PASS claimed.
- Scope is Stage evidence + CaseArchive + DurableMutation + trust-anchor module + synthetic tests.

## E3 behavioral evidence observed
- Original CS1 durable regression remained `24/24 PASS` after trust-anchor integration.
- Trust-anchor adversarial suite after compatibility fix: `7/7 PASS`.
- Durable + trust-anchor focused suite: `31/31 PASS`.
- Full Director suite after final witness hardening: `208/208 PASS`.

## Proven closures
- Removing durable receipt fields and its transaction journal no longer converts a new categorized receipt into legacy; the independent policy rejects replay.
- Deleting the policy as well is detected by the receipt-store policy witness on restart.
- Genuine pre-adoption categorized receipt IDs are captured once in an immutable legacy allowlist.
- UNRESOLVED/NOT_RELEVANT committed replay remains outside durable-document enforcement.
- The control-root parent chain is pinned for the complete public durable operation, so the reproduced control-root rename/swap at initial journal create is blocked on Windows.
- Existing root fingerprint, concurrent create, monotonic state, committed re-hash, reserved-root, drive-relative and reparse protections remain active.

## Candidate gates remaining
- Five full-suite PASS runs on this evidence-bearing final tree.
- One Original candidate commit.
- Five full-suite PASS runs on the exact candidate.
- Push and prove local/remote SHA equality.
- Independent read-only exact-diff review; infrastructure failures are not verdicts.
