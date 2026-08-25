# ADR-001 — Host-owned bounded planner loop

Status: accepted for v0.2.0-rc1

Context / REQ-IDs:
REQ-AG-004 through REQ-AG-023 require a real model planner while the Runtime,
not the model, remains the authority for case identity, policy, protected-core
gates, tool invocation, persistence, and termination.

Options considered:

1. Existing custom Orchestrator + OpenAI Responses/model adapter.
2. OpenAI Agents SDK Runner.
3. Hybrid wrapper around an SDK runner plus the existing executor.

Decision:
Choose option 1. Add an explicit `AgentRunController` under the existing
Orchestrator boundary. It obtains a strict structured proposal through a model
adapter, independently validates it through `AgentPolicyEngine`, then invokes
the existing `GuardedToolExecutor` only when authorized.

Why this is the smallest reliable change:

- The baseline already owns SQLite transactions, CASE-ID scope, source/Citator
  enforcement, `DEF-014`, tool schemas, idempotency, audit events, and final
  advisory composition.
- The official Agents guidance describes an SDK runner that can own a loop,
  tools, sessions, and approvals. That ownership would introduce a second loop
  whose stop/policy semantics must be constrained back to this Runtime.
- A hybrid provides no measured v0.2 benefit but adds an integration boundary
  for tool calls, tracing, and session state.

Files / runtime classes:

- `src/iran_legal_agent/agentic.py`: `AgentPlanner`, `AgentStepProposal`,
  `AgentPolicyEngine`, `AgentStepExecutor`, `AgentRunController`,
  `AgentRunBudget`, `AgentRunStateView`, `AgentStepResult`.
- `src/iran_legal_agent/model_provider.py`: strict proposal-capable provider
  interface, deterministic test provider, optional OpenAI Responses adapter.
- `schemas/agent-step-proposal.schema.json`: portable strict proposal schema.

Dependencies / tool availability:

The real provider is optional and requires a configured official SDK/model and
credential. Function/hosted tools are not granted to the provider. The Runtime
passes only a filtered catalog and invokes local protected tools itself.

Non-scope:

No Agents SDK adoption, hosted tools, browser/web search, MCP expansion,
specialist swarm, direct source retrieval enablement, or Legal Reasoning Engine.

Tradeoffs:

The host-owned loop intentionally has less convenience than an SDK runner and
requires explicit schema/policy/trace code. It gives auditable, finite control
and keeps SESSION HISTORY distinct from structured legal case state.

Validation that challenges the decision:

Schema rejection, unknown tool, CASE-ID/state-version mismatch, disabled source,
false completion, repeated no-gain loop, tool error, cross-case attempt, and
provider failure tests must all prove the policy/executor remains authoritative.

Revisit trigger:

Only after an evaluated need for SDK-native features and a proposed integration
can preserve the same host-owned authorization, case state, trace privacy,
budget, and finite-loop controls with no P0/P1 regression.
