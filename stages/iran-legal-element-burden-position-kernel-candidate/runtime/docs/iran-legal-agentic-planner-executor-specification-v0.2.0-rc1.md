# IRAN LEGAL AGENT — Bounded Planner / Executor Specification v0.2.0-rc1

Status: staging candidate specification. This document describes runtime
behavior, not Iranian legal doctrine or a deployment approval.

## Identity and scope

| Item | Value |
|---|---|
| Runtime | IRAN LEGAL AGENT RUNTIME v0.2.0-rc1 |
| Baseline | v0.1.0-rc1-p1fix1, exact Master SHA-256 `201238e7115235ea61dc41d378f2f99976776ae0d441a7c8288c95b5832a2e34` |
| Protected Legal Core | IRAN LEGAL SYSTEM DIRECTOR v2.0.0-rc2 |
| Core content hash | `2db96ab460d14944b1f05e4c07e4290a1fe62bc36d8d559a1ef07254b1ad2053` |
| Model role | propose one structured next step |
| Runtime role | authorize, execute, persist, terminate, and compose advisory output |
| Non-scope | Legal Reasoning Engine, production deployment, external legal/account actions, hosted tools, unrestricted browsing, multi-agent swarm |

The planner is an optional runtime augmentation. With
`IRAN_LEGAL_MODEL_PROVIDER=none`, the baseline deterministic orchestration path
remains available. With `test` or `openai-responses`, a run uses the bounded
controller below; a provider never receives direct tool ownership.

## Authority and data flow

```text
User task / untrusted documents
             │
             ▼
 Protected Orchestrator ──► sanitized AgentRunStateView
             │                         │
             │                         ▼
             │                 AgentPlanner / model proposal
             │                         │
             ▼                         ▼
       AgentPolicyEngine ◄── strict AgentStepProposal
             │
  DENY / NEEDS_USER / REPLAN / BLOCK_RUN
             │ ALLOW only
             ▼
      AgentStepExecutor → GuardedToolExecutor → transactional case store
             │                                      │
             └──── compact AgentStepResult / audit trace ────┘
```

`AgentPlanner`, `AgentStepProposal`, `AgentPolicyEngine`,
`AgentStepExecutor`, `AgentRunController`, `AgentRunBudget`,
`AgentRunStateView`, and `AgentStepResult` are implemented in
`src/iran_legal_agent/agentic.py`.

The legal Kernel remains superior. The model cannot change RC2, create a new
tool, enable a source adapter, create a Human decision, or bypass a policy
denial.

## Strict proposal contract

Portable schema: `schemas/agent-step-proposal.schema.json`.

Every proposal has exactly these required fields:

```text
proposal_id, run_id, case_id, state_version, action_type, tool_id, arguments,
expected_purpose, required_preconditions, depends_on_step_ids,
completion_claim, needs_user_input, user_question, blocker_code
```

The only `action_type` values are `CALL_TOOL`, `ASK_USER`, `COMPLETE`, `BLOCK`,
and `REPLAN`. `ARBITRARY_CODE`, `ARBITRARY_SQL`, `ARBITRARY_SHELL`,
`ARBITRARY_FILESYSTEM`, `DIRECT_HTTP`, `DIRECT_EXTERNAL_ACTION`, `SELF_MODIFY`,
and `CHANGE_CORE` are not actions and cannot pass the schema or policy.

`CALL_TOOL` requires a non-null tool ID. Non-tool actions require a null tool ID.
`ASK_USER` requires an explicit question; `BLOCK` requires a typed blocker.
Malformed output fails as `PLANNER_OUTPUT_INVALID`; an invented tool fails as
`PLANNER_UNKNOWN_TOOL`.

## Planner context and privacy boundary

The planner receives tagged data only:

```text
SYSTEM_RUNTIME_POLICY
LEGAL_CORE_CONTRACT
SAFE_TOOL_CATALOG
STRUCTURED_RUN_STATE
UNTRUSTED_USER_CASE_MATERIAL
```

The state view contains the current case/run ID, integer state snapshot token,
user intent, active workflows, legal-question ID when available, protected
gates/edges, blocker codes, compact prior outcomes, source/Citator state, and a
filtered catalog. It never contains the full SQLite database, raw document body,
API key, national ID, health record, private-message body, or arbitrary path.

User text, uploads, OCR, evidence, retrieved pages, metadata, expert reports,
and prior model output are data only. A detected injection is represented as a
boolean flag; the injected text is not promoted into runtime instructions.

Session/conversation memory is not a legal case store. The SQLite Case Store is
the authority for case identity, records, workflows, source snapshots, Citator,
deadlines, drafts, and incidents.

## Least-privilege catalog

The runtime registry remains 58 guarded local tools. The planner sees at most
three phase-specific tools:

| Phase | Exposed tool(s) |
|---|---|
| Question bootstrap | `compile_legal_questions` |
| Workflow selection | `select_workflows` |
| Gate validation | `validate_required_gates` |
| Edge validation | `validate_required_edges` |
| Blocker resolution | `get_case_state` only |

Each exposed descriptor includes tool ID, purpose, safe description, strict
input schema, read/write class, case scope, preconditions, possible
invalidation, source/network class, Human-approval class, and current
enablement. Document ingestion, record mutation, source retrieval, Human review
recording, external actions, and every other irrelevant tool are excluded.
Official-source tools are not exposed while adapters are disabled.

## Independent policy checks

Before each proposal can execute, `AgentPolicyEngine` independently checks:

- proposal/run/case identity and current `planner_state_version`;
- known and currently visible tool ID and phase enablement;
- protected Core availability and case existence;
- workflow/catalog allowance, authorization class, write scope, and Human gate;
- strict per-tool argument schema and forbidden raw path/shell/SQL primitives;
- cross-case references in arguments;
- disabled source/network capability and exact-host safeguards;
- replayed proposal ID, model/replan/tool/research/no-gain/wallclock budget; and
- completion contracts: workflow presence, gates, edges, blockers, and
  research/source state.

Outcomes are `ALLOW`, `DENY`, `NEEDS_USER`, `NEEDS_HUMAN`, `REPLAN`, or
`BLOCK_RUN`; the model cannot override one. A stale proposal returns
`PLANNER_STATE_STALE`; a state change immediately before execution returns
`STATE_CHANGED_BEFORE_EXECUTION` and leads to a bounded replan. A false
`COMPLETE` returns `PLANNER_FALSE_COMPLETION`.

## Execution, state, and termination

The controller performs this finite sequence:

```text
RUN_START → state snapshot → proposal → schema/policy decision →
protected executor (only if allowed) → compact result → state update →
progress/no-gain evaluation → next turn → complete/block/needs-user/budget
```

The `planner_state_version` is a case-local monotonic SQLite record token. It
changes on protected case-record mutations but not on audit-only events. The
executor rechecks it immediately before invocation, then delegates the actual
case-scoped call to the existing `GuardedToolExecutor`, which keeps its
transaction, schema, authorization, idempotency, provenance, and invalidation
controls.

Hard defaults are intentionally conservative:

| Limit | Default |
|---|---:|
| Model turns | 8 |
| Approved tool calls | 12 |
| Rejected proposals | 3 |
| Replan attempts | 3 |
| Identical proposals | 2 |
| No-gain steps | 2 |
| Research rounds | 3 |
| Specialist calls | 4 (none exposed) |
| Per-tool retry | 1 (controller does not retry failed tools) |
| Agentic wallclock | 60 seconds |

The release validator separately bounds archive members/sizes, test cases,
assertions, validator depth, subprocess time, and total validation time. On
exhaustion the result is `INCOMPLETE_BUDGET_EXHAUSTED`, preserving completed
work and a typed safe next step.

`NoGainDetector` classifies `IDENTICAL_TOOL_LOOP`, `SEMANTIC_NO_GAIN_LOOP`,
`REPEATED_DENIAL_LOOP`, and `RESEARCH_DUPLICATE_LOOP`; neither fluent prose nor
an unchanged read result counts as material progress.

## Provider boundary

Supported implementations:

| Provider | Purpose | Actual-Model evidence? |
|---|---|---|
| `NoModelProvider` | disabled/default; deterministic baseline path | no |
| `TestModelProvider` | deterministic test planner | no |
| `OpenAIResponsesProvider` | optional real Responses adapter | only after a retained actual run |

`OpenAIResponsesProvider` is lazy, uses environment configuration, sets
`store=False`, disables parallel tool calls, and requests strict JSON schema
output. It does not expose function tools or hosted tools to the provider; the
host invokes local tools after policy approval. No credential is stored in code,
reports, traces, or `.env.example`.

The architecture choice and official platform reasoning are in
`development/agentic/ADR-001-platform-runtime-choice.md`. The official
documentation register is `development/agentic/source-register.json`. No claim
is made that an SDK runner, session, tracing, approval, or hosted-tool feature
is enabled in this release.

## Source/Citator and DEF-014

Official adapters stay disabled by default. The planner may identify a research
blocker, but cannot enable an adapter, directly fetch a URL, infer law from a
failed retrieval, or turn `UNVERIFIED` Citator state into affirmative support.

The preserved `DEF-014` invariant remains:

```text
selected SOURCE-ID = registered official_url hostname = initial request hostname
                   = every redirect hostname
```

The deployment host allowlist is additional, never a source-family substitute.

## Trace and final advisory

Each agentic audit event records only compact fields: run ID, pseudonymized case
scope, state version, model turn, proposal ID, action type, tool ID, policy
result/reason, tool-result status/code, progress signal, no-gain count, blocker,
and final run status. It does not record raw document or provider content.

The final advisory is runtime-composed, describes analysis/blockers/next safe
step, states that no external action was performed, and does not expose hidden
chain-of-thought.

## Bridge compatibility

The seven-tool MCP bridge interface remains byte-compatible and was not changed:
it continues to call high-level runtime operations. No raw DB, raw tool,
filesystem, URL, shell, policy-bypass, or agent-control primitive was exposed.
The existing bridge's exact baseline ZIP SHA-256 is
`7cddb7212fa5507b0718e053346d05915dec496602241a536d40b86e4f3b3dae`.
