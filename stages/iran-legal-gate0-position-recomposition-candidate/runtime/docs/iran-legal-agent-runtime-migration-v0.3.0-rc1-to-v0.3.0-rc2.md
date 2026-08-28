# Migration and rollback: v0.3.0-rc1 to v0.3.0-rc2

## Custody

- Approved source baseline: `iran-legal-agent-runtime-source-v0.3.0-rc1.zip`
- Baseline SHA-256: `01a4cdf7f6a81f5baf836c1b179329e75dee21e44e7cd312f4c124c5e89e3a16`
- Protected Legal Core SHA-256: `2db96ab460d14944b1f05e4c07e4290a1fe62bc36d8d559a1ef07254b1ad2053`
- Target: new staging tree `v0.3.0-rc2`; the baseline and rollback files remain immutable.

## Adoption sequence

1. Retain the exact baseline ZIP and checksum outside the candidate.
2. Extract rc2 into a new private directory; never overlay rc1.
3. Use a fresh private data root and allow SQLite migration `002_source_watch_identity.sql` to add the active-watch uniqueness index.
4. Run the complete deterministic, adversarial, bridge, static, package, and integrity validations.
5. Do not copy a qualification artifact from test fixtures. A real source requires its own out-of-band reviewed artifact and pin.
6. Keep live, Human Gold, Actual Model, ChatGPT Live, and production gates separate.

## Rollback

Stop the rc2 process, preserve the rc2 data root for investigation, and restart the exact rc1 baseline in its own prior data root. Do not open an rc2-migrated database with rc1. No automated rollback, deletion, or state conversion is performed.

