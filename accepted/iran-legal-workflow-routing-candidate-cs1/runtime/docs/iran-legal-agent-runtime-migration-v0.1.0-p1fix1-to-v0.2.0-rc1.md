# Migration and rollback — v0.1.0-rc1-p1fix1 → v0.2.0-rc1

## Identity and active surface

| Field | Value |
|---|---|
| Current | IRAN LEGAL AGENT RUNTIME v0.1.0-rc1-p1fix1 |
| Target | IRAN LEGAL AGENT RUNTIME v0.2.0-rc1 |
| Core | RC2 remains byte-identical and read-only |
| Consumers | local CLI/API and the existing seven-tool MCP bridge |
| Rollback artifact | exact baseline Master ZIP |
| Rollback SHA-256 | `201238e7115235ea61dc41d378f2f99976776ae0d441a7c8288c95b5832a2e34` |

## Preserve / replace / do not co-install

- Preserve the protected RC2 directory, baseline Master ZIP, source-adapter
  status policy, `DEF-014`, case-data backups, bridge ZIP reference, and historic
  baseline evidence.
- Replace only inside a new runtime directory: runtime source/package, target
  configuration, v0.2 docs, schemas, and v0.2 validation evidence.
- Do not put v0.1 and v0.2 source trees in one active
  `IRAN_LEGAL_RUNTIME_ROOT`. Do not point one bridge deployment ambiguously at
  both runtime versions.
- Do not reuse a production/database state without a separate operator-backed
  migration and backup check. This delivery is staging only.

## Preconditions

1. Verify target Master checksum and nested archive safety.
2. Retain the exact baseline Master and a private case-data backup.
3. Confirm `IRAN_LEGAL_RUNTIME_ROOT` selects exactly one version.
4. Keep `IRAN_LEGAL_MODEL_PROVIDER=none` unless a separately approved real
   provider evaluation is being performed.
5. Keep official-source adapter environment variables empty/default-disabled.

## Exact adoption sequence

1. Extract the target runnable runtime ZIP into a new, empty, private directory.
2. Verify `runtime-defaults.json`, `agent-step-proposal.schema.json`, and RC2
   integrity through the shipped validation command.
3. Use a fresh private data root for staging acceptance.
4. Run deterministic tests and a fresh-session `core verify` / case-create /
   bounded run acceptance.
5. If connecting the existing bridge, configure it to the single target runtime
   only; exercise the seven high-level operations without claiming Live ChatGPT
   acceptance.
6. Do not enable external actions, source adapters, or a real model solely to
   complete this migration.

## Fresh acceptance and rollback triggers

Fresh-run acceptance: a new case can be created; a TestModelProvider run
produces a finite audit trace, policy decisions, and an incomplete gated result
without external action. A real provider requires its own Actual-Model evidence.

Rollback immediately if RC2/DEF-014 validation fails, planner policy can execute
an unexposed tool, case/state isolation fails, a P0/P1 appears, package hash
mismatches, or the target cannot initialize. Restore the retained baseline into
one active directory and keep target evidence for investigation.

Owner authorization required for production deployment, database migration,
bridge routing change, actual provider credential use, source-adapter enablement,
or external legal/account action.
