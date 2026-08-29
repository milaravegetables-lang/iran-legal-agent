# IRAN-LEGAL-MATTER-PROCEEDING-TOPOLOGY-001 — Validation Evidence

- Mode: Apply
- Attempt: Original
- Baseline: `23cbbf576dc21be4ce492b2994049d5488d5ef3e`
- Stage blocker: `LINKED_MATTER_PROCEEDING_TOPOLOGY_MISSING`
- Environment: Windows 11 local isolated Git worktree; synthetic test data only.

## E2 static / focused

- `git diff --check`: PASS.
- Python compile of matter_topology, matter_store, case_ingest, case_archive, case_director: PASS.
- Focused Matter/Director/Ingest-CS1 tests: 18/18 PASS on final pre-candidate tree.
- Changed/untracked Stage files inspected: 13.
- Protected Legal Core / Project Source path matches: 0.
- Private Case Vault path matches: 0.
- Limited secret-pattern hits in changed files: 0.
- Runtime model/network import hits in changed files: 0.
- `gitleaks`: unavailable; no PASS claimed for gitleaks.

## E3 behavioral

Synthetic behavior proves proceeding-scoped roles, same-entity role reversal, criminal-to-civil linkage, judge-discipline as a distinct related proceeding, SHA-bound judgment references, cross-Matter fail-closed behavior, reparse-point rejection, plan-hash invalidation on Matter changes, and ingest crash/idempotency behavior.
## Final pre-candidate stability

Five independent read-only full-suite runs on the exact final pre-candidate tree:

1. 191/191 PASS — 17.268s
2. 191/191 PASS — 17.907s
3. 191/191 PASS — 18.501s
4. 191/191 PASS — 17.655s
5. 191/191 PASS — 17.728s

## Candidate / review gates

Candidate hash: pending creation.
Exact-candidate five-run gate: pending until candidate exists.
Remote SHA equality: pending until push.
Independent exact-diff review: pending until exact candidate exists.

No release PASS is claimed by this evidence file until those gates complete.