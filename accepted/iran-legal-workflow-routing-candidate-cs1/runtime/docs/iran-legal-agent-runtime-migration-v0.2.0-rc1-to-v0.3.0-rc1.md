# Migration: v0.2.0-rc1 → v0.3.0-rc1

## Identity and scope

| Item | Value |
|---|---|
| Current identity | IRAN LEGAL AGENT RUNTIME v0.2.0-rc1 (frozen staging baseline) |
| Target identity | IRAN LEGAL AGENT RUNTIME v0.3.0-rc1 (source freshness staging candidate) |
| Protected core | IRAN LEGAL SYSTEM DIRECTOR v2.0.0-rc2, byte-preserved |
| Active surface | local advisory runtime only; bridge remains unchanged |
| Added capability | local/case-scoped watch, immutable source-change record, bounded stale propagation, CLI inspection/recording |
| Not added | live adapter enablement, polling daemon, automatic promotion, model source-refresh authority, production action |

## Preserve / replace / do not co-install

- Preserve the exact v0.2.0-rc1 Master ZIP and checksum as rollback.
- Extract v0.3.0-rc1 into a **new** private directory and use a **new** private
  data root for staging acceptance.
- Do not overwrite the frozen core, the v0.2 source tree, or any historical
  snapshots.
- Do not co-install two active runtime versions against the same SQLite data
  root during evaluation.

## Data behavior

No SQL schema migration is needed because records are versioned generic
envelopes.  New record types are `SOURCE_WATCH` and `SOURCE_CHANGE`.

Existing source snapshots created by v0.2 lack the new full rendition manifest.
They remain historical data, but they must be treated as incomplete for an
affirmative current-law conclusion until re-observed through the new contract.
No record is silently upgraded.

## Safe sequence

1. Verify the new package hash and the protected core hash.
2. Run the shipped deterministic test matrix and static review in an isolated
   staging root.
3. Create a synthetic case and verify that source-freshness status shows no
   network access or automatic promotion.
4. Validate an adapter qualification packet separately before enabling any
   source ID.  This delivery does not authorize that action.
5. Run side-by-side acceptance with a new data root and retain the v0.2
   rollback artifact.
6. Obtain explicit owner approval before changing an active deployment.

## Rollback triggers

Rollback/stop immediately if a core integrity check fails, any P0/P1 finding
is open, source-host binding weakens, a stale artifact can be returned as
current, an adapter becomes enabled without a separate acceptance record, or a
live scheduler/action is introduced without authorization.
