# Validation Evidence — INTELLIGENT-CASE-INGEST-001 CS1

Failed Original: `36382b8b89232b68ad13aff0130e160c1972a46d`
Attempt: Corrective Successor 1

## Original review
`REVIEW: FAIL`

Material defects:
1. Case-sensitive queue exclusion on Windows.
2. Pre-created queue target reparse/collision could falsify movement.
3. Raw move could occur before durable final receipt, leaving an unrecoverable interruption window.

## CS1 behavior
- Queue names are compared with `casefold()`.
- Queue target reparse points fail closed.
- Pre-existing regular target plus active raw source fails closed as collision.
- Receipt lifecycle is durable `PENDING` then terminal `COMMITTED`.
- Retry can recover when raw source was already moved but final receipt persistence was interrupted.
- Recovery reuses ingest-bound case/document/statement/event records instead of duplicating them.
## Behavioral evidence
- Focused Original+CS1 ingest tests: `18/18 PASS`.
- Full Director suite after CS1: `177/177 PASS`.
- Final LF-canonical pre-candidate stability: five consecutive runs, each `177/177 PASS`.
- Failure injection interrupts after raw movement and before COMMITTED receipt persistence; retry recovers from durable PENDING state with one case, one document, one event and no active raw duplicate.
- Queue-name case variants are rejected.
- Pre-created queue target reparse and regular collision are rejected while active raw source remains.

## Scope/security before staging
- `git diff --check`: `PASS`.
- Python compile: `PASS`.
- Protected Legal Core / Project Source diff: `0`.
- Private Case Vault path diff: `0`.
- Limited secret scan hits: `0`.
- New model/network import hits: `0`.
- `gitleaks`: `UNAVAILABLE`; no PASS claim.
