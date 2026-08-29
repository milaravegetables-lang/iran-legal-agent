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
