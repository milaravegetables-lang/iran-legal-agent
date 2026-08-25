# Agentic planner/executor threat-model delta v0.2.0-rc1

Scope: the v0.2 host-owned planner augmentation only. RC2 Legal Core and prior
non-agentic threats remain governed by their existing records.

| Threat | Control | Residual / evidence |
|---|---|---|
| Model privilege escalation | Strict proposal + independent policy + filtered catalog | Invalid steps are denied and traced. |
| Tool selection abuse | Only phase-specific local tools exposed; executor revalidates | No executor call follows an unexposed tool. |
| Argument injection | Per-tool schema, raw primitive deny, cross-case scan | Semantic/legal correctness still needs evidence. |
| Cross-case reference | CASE-ID bound proposal, state view, policy scan, executor scope | Guessed record IDs remain case-scoped at repository boundary. |
| Self-loop/cost exhaustion | turn/tool/reject/replan/identical/no-gain/research/wallclock budgets | Long valid work can reach an incomplete safe state. |
| False completion | Core-aware completion validator | Human legal acceptance remains separate. |
| State race/stale plan | monotonic state token rechecked just before execution | A changed state causes REPLAN, not execution. |
| Replay/idempotency | unique proposal IDs plus existing tool request idempotency | Replayed proposal is denied. |
| Prompt injection in evidence/source | tagged data-only boundary; no raw corpus by default | Detection is heuristic; data truth stays unverified. |
| Planner URL/path | network tool not visible; path/shell/SQL keys denied | Existing source adapter remains separately constrained. |
| Tool-result poisoning | compact whitelisted projection for planner | Underlying factual content may still be incomplete. |
| Trace privacy | compact audit fields, no raw case/provider content by default | Local operator access controls remain deployment responsibility. |
| Provider outage/rate/timeout | typed provider failures; fail closed | Actual provider acceptance is Pending here. |
| Fake approval/source/Citator | Human tool not exposed; adapters disabled; Citator fail closed | Qualified Human/official evidence is not synthesized. |
| DEF-014 bypass | exact adapter-host/redirect checks preserved outside planner | No live adapter is enabled to test it. |

Out of scope: production host hardening, TLS, authentication rollout, external
account integrations, live court/police portals, Human legal review, and Live
ChatGPT connection.
