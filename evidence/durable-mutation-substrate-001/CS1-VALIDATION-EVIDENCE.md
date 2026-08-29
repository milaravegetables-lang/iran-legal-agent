# CS1 Validation Evidence — Durable Mutation Substrate 001

Stage family: `IRAN-LEGAL-DURABLE-MUTATION-SUBSTRATE-001`
Attempt: Corrective Successor 1
Parent: `551dd017bb19653f0148bd96570457208fa7e84b`

## E1 — artifacts
- Modified `integration/chatgpt-director/durable_mutation.py`.
- Modified `integration/chatgpt-director/case_archive.py`.
- Extended synthetic adversarial tests in `integration/chatgpt-director/tests/test_durable_mutation.py`.
- No real case content or Protected Legal Core mutation.

## E2 — static evidence observed
- `py_compile`: PASS.
- `git diff --check`: PASS.
- Protected/private paths in CS1 diff: 0.
- Runtime model/network import pattern hits: 0.
- Secret pattern hits: 0.
- `gitleaks`: unavailable; no PASS claimed.

## E3 — behavioral evidence observed
- CS1 adversarial suite: `24/24 PASS`.
- Focused substrate + ingest + security regression: `47/47 PASS`.
- Full Director suite: `201/201 PASS`.
## Proven defect closures
- Windows directory durability uses `FlushFileBuffers` on a directory handle opened with backup semantics; failure is fatal before materialization.
- Same transaction ID is serialized by a Windows kernel named mutex; journal creation is create-exclusive and state writes cannot regress.
- Configured roots are bound by normalized path + filesystem identity and revalidated on journal reads.
- Managed destinations under control or source roots fail closed.
- Windows drive-relative paths such as `C:escape.bin` fail closed.
- Destination and journal parent chains are pinned with no share-delete during publication/state replacement; hostile rename probes are blocked.
- New case-ingest receipts carry durable version binding; deleting the durable pointer/marker while the deterministic journal exists is rejected.
- Committed replay still re-hashes current document bytes and verifies Case document metadata.

## Review infrastructure before candidate
- Codex pre-review did not return a verdict because it diverted into local review Skill loading; not a review attempt.
- Cursor reviewer failed connection; not a review attempt.
- Claude reviewer failed authentication with revoked OAuth token; not a review attempt.
- OpenCode fallback did not return a verdict; not a review attempt.
- Tool-free exact-diff audit found no additional material defect after the final three race tests.

## Remaining candidate gates
- Five full-suite runs on this evidence-bearing final tree.
- One CS1 candidate commit.
- Five full-suite runs on the exact candidate.
- Push and local/remote SHA equality.
- Independent read-only exact-diff review; CS1 has no further mutation attempt if substantively FAIL.