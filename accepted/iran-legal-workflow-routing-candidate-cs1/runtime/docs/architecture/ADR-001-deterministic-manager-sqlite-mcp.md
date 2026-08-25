# ADR-001: Deterministic manager, SQLite repository, and separate MCP bridge

Status: Accepted for v0.1.0-rc1  
Date: 2026-08-14

## Context

The protected legal workflow core is immutable, the runtime must terminate finitely, case data is sensitive, and the build environment has Python/Pydantic but no OpenAI Agents SDK, MCP SDK, FastAPI, or live model credentials. Current official OpenAI documentation distinguishes code orchestration from model-directed handoffs and describes plugins as skills and/or MCP servers.

## Decision

Use a deterministic code-owned manager with optional model providers; a versioned SQLite repository behind an interface; a strict guarded tool registry; a dependency-free local HTTP API; and a separate high-level MCP bridge package. Do not instantiate autonomous specialist agents in RC1. Keep all external and hosted capabilities disabled until verified.

## Consequences

- Loop ceilings, legal gates, state transitions, and authority are deterministic and testable.
- The runtime works locally without a model or network, while Actual-Agent acceptance remains Pending.
- SQLite is appropriate for local/staging use but not claimed as a multi-node production store.
- The MCP bridge can be protocol-tested locally, but ChatGPT live connection and production HTTPS/auth remain Pending.
- Future providers or repositories must satisfy the frozen interfaces and all compatibility regressions.

## Rejected alternatives

- Prompt-only agent: no executable state, tools, or enforcement.
- Dozens of autonomous domain agents: excessive authority diffusion and loop risk.
- SDK-required runtime: unavailable in the current evidence environment and unnecessary for deterministic controls.
- Chat/session memory as case storage: lacks the required structured transactional authority.
- Direct internal API exposure to ChatGPT: too broad and unsafe.
