# Iran Legal Agent Runtime v0.3.0-rc2 corrective release

STAGING-ONLY CORRECTIVE CANDIDATE

This candidate corrects the four reproduced source-freshness P0 defects and only their directly dependent foundations. It is not a legal service, deployment, live-source acceptance, or production-readiness claim.

## Gates

- P0 closure precedes foundational P1 acceptance.
- Foundational P1 scope is conditional on P0 closure.
- Production gate: HOLD pending live and Human evidence.
- Live workspace acceptance: pending.
- Actual Model acceptance: pending.
- Official-source live acceptance: pending.
- Iranian-lawyer Human Gold acceptance: pending.
- Production pilot acceptance: pending.

## Scope boundaries

- No deployment, installation, live-adapter enablement, scheduler activation, or external legal action.
- Coverage expansion: OUT OF SCOPE.
- No protected-core bytes or legacy rollback bytes are modified.
- No automatic amendment, repeal, legal-effect, authority-relation, or conclusion promotion is introduced.

## Corrective behavior

1. Consequential reads reconcile TTL expiry with trusted server time and atomically stale dependent artifacts.
2. Observation time is bound to `retrieved_at`; caller substitution, excessive future skew, and time rollback fail closed.
3. Document identity is strict and immutable across adapter, canonical locator, stable document key, publication, issue, and span.
4. Freshness is bound to exact observed snapshot lineage; equal bytes on another document do not share proof.
5. One database-constrained active watch exists per identity and tier; repeated registration is idempotent.
6. Observation, binding, watch update, invalidation, and `SOURCE_CHANGE` creation share one transaction.
7. Source snapshots, authorities, and Citator results carry validated protected-core contract projections.
8. Adapter eligibility requires an exact, source-specific, expiring, independently reviewed, SHA-256-pinned acceptance artifact. No such artifact is included or activated here.

## Official-source research inputs

Fresh Web research was limited to official platform documentation and official Iranian legal/judicial publication-service pages. Official online text remains evidence with provenance and freshness limits; it is not treated as infallible merely because an HTTP request succeeded.

## Independent evidence boundary

Source intake was performed in an isolated context that could not inspect the design, candidate changes, or prior conversation. Final preservation review must be separately bound to the exact baseline and final candidate hashes; until that review and deterministic replay pass, release evidence remains staging-only.

## Local validation snapshot

- Full deterministic suite: 155 discovered; 151 passed; 0 failed; 4 explicitly Pending/Skipped.
- Corrective regression suite: 11 passed; 0 failed.
- Pending evidence classes: Actual Model, official-source live acceptance, Iranian-lawyer Human Gold, and ChatGPT Live acceptance.
- Static validation command: `python scripts/validate_corrective_release.py --output <outside-candidate-report.json>`.
- Deterministic packaging command: `python scripts/package_corrective_release.py <outside-candidate.zip> --manifest <outside-candidate-manifest.json>`.
