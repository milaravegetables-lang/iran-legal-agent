# Iran Legal Agent — Desktop Commander Entrypoint

Stage: `IRAN-LEGAL-LOCAL-AGENT-DESKTOP-COMMANDER-001`
Status: candidate until exact-commit final review passes.

## Stable target

After acceptance, Desktop Commander should invoke:

`%LOCALAPPDATA%\IranLegalProject\agent-current\integration\desktop-commander\run-agent.ps1`

The launcher reads `%LOCALAPPDATA%\IranLegalProject\LOCAL-AGENT-BINDING.json`, verifies the deployed Git commit, verifies the 20-Source legal baseline through the runtime binding check, and only then forwards a bounded JSON operation.

## Invocation contract

Send exactly one JSON object on stdin:

```json
{"operation":"verify","payload":{}}
```

Example from PowerShell:

```powershell
'{"operation":"verify","payload":{}}' |
  & "$env:LOCALAPPDATA\IranLegalProject\agent-current\integration\desktop-commander\run-agent.ps1"
```

For substantive case work, use existing runtime operations such as `case_analyze`, `workflow_select`, `position_assess`, and `predraft_check`; do not invent operation names.

## ChatGPT routing

If the user explicitly says to use the Iran Legal Agent, invoke this entrypoint when Desktop Commander is available.
For implicit Iranian-law questions, follow `router-contract.json`: route here only when the current chat has Desktop Commander and the exact local binding verifies. If local execution is unavailable, state that fact and fall back only to legal Sources/Skill actually loaded in the chat.

Do not treat launcher output as legal authority by itself. The authority remains the verified Project Instructions, 20 legal Sources, source snapshots/currentness evidence, case evidence, workflow/Position state, and required Human/Live gates.

## Security boundary

This integration exposes no raw shell command selected by the user and no new runtime tool. The operation allowlist is fixed. The deployed Agent root, data root and Python interpreter must remain inside `%LOCALAPPDATA%\IranLegalProject`. The worktree must be clean and exactly match the approved commit. Any mismatch fails closed.

## Data

Persistent case state is stored under `%LOCALAPPDATA%\IranLegalProject\data`. Test executions must use a separate disposable data directory. Do not copy secrets or unrelated project data into the Agent root.

## Current limitations

Official source adapters remain Pending unless separately implemented and live-accepted. This local entrypoint does not make them operational and does not create a production ChatGPT plugin/MCP installation.

`Platform compliance: unverified`

`Live workspace acceptance: pending`

## AI-backed Agent query

For a natural-language legal answer from the separate local AI Agent, use:

```json
{"operation":"ai_query","payload":{"question":"سؤال حقوقی کاربر"}}
```

Provider failover is read-only and ordered: existing paid Cursor Agent first, then Codex, then Claude, then the configured free OpenCode/Nemotron fallback. A provider failure never resets legal Stage/candidate identity and never grants write/external-action authority.

If all AI providers are unavailable, the launcher returns `AI_PROVIDER_UNAVAILABLE`. ChatGPT may then use only legal Sources/Skill actually available in that chat and must clearly state that the separate local AI Agent did not execute.
