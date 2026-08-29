# CS1 Validation Evidence — Persistence Trust Anchor 001

Stage family: `IRAN-LEGAL-PERSISTENCE-TRUST-ANCHOR-001`
Attempt: Corrective Successor 1
Parent: `2b57b2c57b4de2483f348a309dcb04487998c6ea`

## E1 — artifacts
- External sibling trust control-plane with per-archive anchor identity.
- Case-root policy SHA is cross-bound to external anchor and receipt-store witness.
- Control-root operation pinning remains active for durable journal operations.
- Synthetic tests only; no real case content.

## E2 — static evidence observed
- `py_compile`: PASS before final gate.
- `git diff --check`: PASS before final gate.
- No Matter/Criminal/Protected/private-case mutation intended.
- `gitleaks`: unavailable; no PASS claimed.

## E3 — behavioral evidence observed
- Trust + relocation focused suite: `11/11 PASS`.
- Full Director suite: `211/211 PASS`.
- Deleting receipt durable fields plus durable journal is rejected after activation.
- Deleting all Case-root trust markers still fails because external anchor remains authoritative.
- Missing external anchor fails closed.
- Genuine pre-durable committed receipts remain allowlisted.
- Case Vault relocation succeeds without snapshot duplication.
- Simultaneous live clone of one archive trust identity is rejected.
- Control-root swap during journal create remains blocked.

## Remaining gates
Five exact final-tree full-suite runs; one CS1 candidate; five exact-candidate full-suite runs; push/SHA equality; independent exact-diff review.