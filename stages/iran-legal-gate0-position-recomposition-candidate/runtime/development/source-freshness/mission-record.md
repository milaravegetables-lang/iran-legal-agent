# Source freshness mission record — v0.3.0-rc1

## Mission

Add a bounded, auditable source-freshness control to the frozen v0.2 runtime so
that changed legal-source bytes cannot leave derived case artifacts appearing
current.

## Authority boundary

- Permitted: local code/docs/tests, immutable local snapshot comparison,
  case-scoped dependency invalidation, web research of public official source
  roles.
- Forbidden: source-adapter enablement, credentials, scraping/polling,
  production deployment, legal-effect automation, court/police/account action,
  evidence change, or alteration of the protected core.

## Completion criteria

1. No network client/scheduler/automatic-promotion authority in the new module.
2. Full rendition manifests default incomplete.
3. Changed snapshot marks bound artifacts stale and emits a change record.
4. Current Citator state needs freshness as an additional gate.
5. Unit, adversarial, regression, static, independent-review, and package
   checks pass; live acceptance remains explicitly Pending.

## Stop conditions

Any P0/P1 defect, core-hash mismatch, unknown source identity, host mismatch,
incomplete rendition, unrestricted loop, evidence mismatch, or demand for a
live connection stops this stage and requires a separate authorized decision.
