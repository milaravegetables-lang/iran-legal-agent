# Validation Evidence — IRAN-LEGAL-LOCAL-AGENT-DESKTOP-COMMANDER-001

- Mode: Apply
- Attempt: Original
- Parent/frozen legal candidate: `51ec4e84203d943d3a5027433e3712a87ad6a7d0`
- Repository: `milaravegetables-lang/iran-legal-agent`
- Scope: Desktop Commander entrypoint, read-only AI failover, local binding/docs, Cursor Agent retarget.
- Protected legal candidate, 20 Project Sources, Skill Core, workflow/schema registries and Position semantics remain unchanged.

## One blocker addressed
The reviewed local legal runtime and Cursor subagent had no stable, hash-bound Desktop Commander entrypoint, and the Cursor Agent still referenced an older Routing worktree path.

## Local boundary
- Stable root: `%LOCALAPPDATA%\IranLegalProject\agent-current`
- Binding: `%LOCALAPPDATA%\IranLegalProject\LOCAL-AGENT-BINDING.json`
- Dedicated Python: `%LOCALAPPDATA%\IranLegalProject\venv\Scripts\python.exe`
- Pydantic `2.13.4`, satisfying `pydantic>=2.10,<3`.
- Agent/data roots are constrained under `%LOCALAPPDATA%\IranLegalProject`.
- External Desktop worktree test correctly failed with `AGENT_ROOT_OUTSIDE_BOUNDARY`.

## Exact-byte deployment recovery
Initial Windows checkout with `core.autocrlf=true` caused `CORE_FILESET_MISMATCH`; Runtime correctly failed closed. No protected hashes were changed. Permanent deployment is checked out with `core.autocrlf=false`.
- pre-final deployment HEAD `51ec4e84203d943d3a5027433e3712a87ad6a7d0`
- clean deployment worktree
- Protected Legal Core byte mismatch `0`
- entire 293-file legal candidate byte mismatch `0`

## Deterministic launcher E2E
Through `run-agent.ps1` against the AppData deployment:
- `verify`: exit 0, Runtime `0.3.0-rc2`, Legal Core `2.0.0-rc2`, tools `58`, adapter records `38`, external actions `false`.
- `binding_check`: `BOUND`; Project Instructions hash matched; Sources `20/20`; mismatches `0`; missing `0`.
- `case_create`: exit 0; exact Persian title round-trip passed.
- `workflow_select`: exit 0; `ok=true`; one workflow selected for the controlled Persian contract-dispute sample.
- Persian intent round-trip exact equality `true`.
- aggregate `E2E_ALL_OK=true`.
- E2E test binding/data artifacts removed after test.

## AI-provider failover E3 smoke
- Cursor Agent authenticated but hit its current account usage limit.
- Failover continued automatically to Codex.
- Codex completed read-only and returned exactly `LOCAL_AGENT_AI_SMOKE_OK`.
- Claude revoked OAuth is recorded only as provider unavailability.
- Free OpenCode fallback eligibility: Muse Spark produced exit 0; Nemotron also demonstrated a temporary upstream 502 path.
- Provider attempts are time-bounded; no endless retry loop.
- No API key, spend authorization, write permission, MCP approval, filing/payment/signing/sending/contact capability was added.

## UTF-8 correction
Windows PowerShell transport defects were found before freeze. Launcher now reads strict UTF-8 bytes, forces UTF-8 output, writes UTF-8 bytes to child BaseStreams, and sets `PYTHONIOENCODING=utf-8`. Final Persian E2E equality checks passed.

## Pre-freeze checks
- both PowerShell parsers: `0` errors
- router/binding JSON parse: PASS
- control characters: `0`
- prohibited execution flags: `0`
- secret-pattern hits: `0`
- protected legal candidate content diff: `0`
- Project Sources diff: `0`
- Cursor Skill Core diff: `0`

## Limitations / pending freeze gates
Official-law adapters remain non-live; Runtime model provider remains `none`; AI is an external read-only local-agent provider layer. ChatGPT Plugin/MCP installation is not claimed. Current-law/live procedural claims require authorized official-source verification.

Remaining gates: exact staged scope/check; commit/freeze; redeploy exact commit under `agent-current`; exact binding file; post-deploy deterministic E2E; realistic legal `ai_query` through Desktop Commander/local launcher; one independent read-only final review. No PASS claim before completion.