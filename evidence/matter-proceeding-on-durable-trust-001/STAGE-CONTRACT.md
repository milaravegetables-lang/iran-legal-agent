# Stage Contract — IRAN-LEGAL-MATTER-PROCEEDING-ON-DURABLE-TRUST-001

Mode: Apply
Baseline: `991c471ae413609f2f6c7ceab9f202a127098c24`
Baseline tree: `199e6b8c989afa397dfddce16ef7176bb6903229`
Maturity target: T2 → T3
Complexity: High
Option: B — bounded incremental restructure

## One blocker
`MATTER_TOPOLOGY_NOT_BOUND_TO_ACCEPTED_DURABLE_TRUST`

## Scope
- Matter / Proceeding topology model and validation.
- Matter persistence/replay on accepted durable mutation substrate.
- Case ingest/director integration required for Matter.
- Synthetic tests and evidence only.

## Prohibitions
- No private/real case content in Git.
- No Criminal implementation mutation in this Stage.
- No model/provider/network runtime dependency.
- No reuse of failed Matter-local transaction journal as authority.
- No rewrite of unrelated accepted architecture.

## Corrective Successor CS1
- Original candidate: `f1979b1390993b1e627f9a53931a62256479520c`.
- Original disposition: FAIL by tool-free exact-diff fallback after external reviewer infrastructure exhausted.
- Material defect: Matter/Proceeding materialization used static reparse checks plus ordinary atomic writes; a directory swap between validation and write produced `MATTER.json`, `MATTER.md`, and proceeding files outside the Vault before fail-closed detection.
- CS1 scope: close this Matter write-path TOCTOU only; no feature expansion and no accepted DurableMutation/Trust rewrite.
- CS1 design: reuse accepted DurableMutation root→parent handle pinning and strict directory flush as a filesystem guard for Matter control files, plan source, entity registry, Matter/Proceeding files, index, projection, and legacy links.
- CS1 acceptance: original exploit blocked with zero external files; Matter and Proceeding parent-swap probes blocked; plan-root swap blocked; all prior behavioral/security/recovery tests remain green; full regression green; independent/fallback exact-candidate review required.
- CS1 rollback: discard `stage/matter-proceeding-on-trust-001-cs1`; accepted main remains unchanged.
- Stop condition: any material CS1 review defect exhausts this Stage family; no CS2.
