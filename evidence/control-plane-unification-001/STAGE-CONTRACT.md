# STAGE CONTRACT — IRAN-LEGAL-CONTROL-PLANE-UNIFICATION-001

Mode: Apply
Stage family: IRAN-LEGAL-CONTROL-PLANE-UNIFICATION-001
Attempt: Original
Baseline commit: 796179897159d6da1e3fc7c98aa24e9c7b65012d

## Single blocker
`workspace/.cursor/agents/iran-legal-agent.md` still defines a historical independent runtime/candidate path while ChatGPT uses the stable Local Director, creating a split-brain control plane.

## Scope / prohibitions
Allowed mutation: replace the Cursor agent prompt with a thin read-only adapter to the accepted ChatGPT + Local Director architecture, plus Stage evidence.
Prohibited: Legal Core, registry content, runtime code, Project Sources, archive data, model/provider installation, deployment before review.

## Invariants / acceptance
- ChatGPT is explicitly the sole user-facing reasoning engine.
- Local Director is the deterministic completeness/routing/validation control plane.
- Stable Director path is `%LOCALAPPDATA%\IranLegalProject\agent-current\integration\chatgpt-director\run-director.ps1`.
- No historical candidate root, Model Provider, Orchestrator, SQLite runtime, or autonomous final legal reasoning remains in the Cursor adapter.
- If Desktop Commander/Director is unavailable, fail honestly; never simulate a run.
- Cursor surface remains read-only and may return evidence/review findings only.

## Checks / rollback / stop
Checks: exact diff scope; banned historical-path/provider scan; required architecture-marker scan; existing 32 tests; independent read-only review.
Rollback: revert this Stage commit or restore baseline prompt from `7961798...`.
Stop: any change outside adapter/evidence, hidden provider/runtime dependency, or reviewer FAIL.