# Iran Legal Agent Runtime ChatGPT Integration Guide v0.1.0-rc1

Status: implemented local MCP bridge; ChatGPT live connection Pending  
Date verified: 2026-08-14  
Bridge: `iran-legal-agent-chatgpt-bridge` v0.1.0-rc1  
Protocol: MCP JSON-RPC 2.0, current version `2025-11-25`; compatibility requests for `2025-06-18` and `2025-03-26`

## What exists

The bridge is executable code, not a design-only schema. It offers newline-delimited stdio and stateless JSON-response Streamable HTTP at `/mcp`. Local integration tests executed initialize, tools/list, tools/call, input rejection, Origin/auth controls, HTTP content negotiation, and a 405 GET response when no SSE listening stream is offered.

It is not installed in ChatGPT and no live workspace was used. The package does not implement production OAuth/resource authorization, stable HTTPS hosting, per-user/per-case ACLs, or an OpenAI-reviewed plugin listing. Consequently:

`ChatGPT Integration: Pending — local protocol acceptance only.`

## Current platform shape

Current OpenAI plugin documentation describes a plugin as skills, an MCP server, or both. This delivery uses the smallest server-backed shape: a separate MCP bridge with seven high-level tools. It does not need a UI to return structured and model-readable results. The runtime remains the state/tool/security authority; ChatGPT conversation history or Project files never become the legal case store.

The production target is one stable authenticated HTTPS Streamable HTTP endpoint such as `https://agent.example/mcp`. Stdio is only for local/client-managed execution. The bridge’s local bearer token is defense-in-depth for staging and is not the production authorization design required for private legal data.

Official references used at freeze:

- `https://developers.openai.com/plugins/concepts/plugins`
- `https://developers.openai.com/plugins/concepts/mcp-server`
- `https://developers.openai.com/plugins/build/mcp-server`
- `https://developers.openai.com/plugins/plan/tools`
- `https://modelcontextprotocol.io/specification/2025-11-25/basic/transports`
- `https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization`

## Exposed tool surface

| Tool | Purpose | Side effect class |
|---|---|---|
| `legal_agent_create_case` | Create an isolated local advisory case | Local state write |
| `legal_agent_get_case` | Read one exact CASE-ID summary | Read only |
| `legal_agent_add_document` | Store caller-selected base64 bytes as immutable untrusted evidence | Local state/file write |
| `legal_agent_analyze` | Run the bounded advisory orchestrator | Local analytical state write |
| `legal_agent_get_status` | Read structured state and blockers | Read only |
| `legal_agent_get_draft` | Return only a current, non-stale advisory draft | Read only |
| `legal_agent_list_blockers` | Read Pending/Blocked/Stale/Invalid items | Read only |

No bridge tool exposes a database query, filesystem path, shell, credential, arbitrary URL, official-source retrieval, raw internal tool, Human approval, court filing, sending, signing, payment, account access, or evidence deletion. Annotations declare no destructive or open-world behavior. Every input schema is strict and rejects extra properties.

## Package and installation order

Use a clean, private Python 3.11+ environment. Never merge over another runtime release.

1. Verify delivery SHA-256 values and the protected-core identity.
2. Extract `iran-legal-agent-runtime-v0.1.0-rc1.zip` into a new directory.
3. Create and activate a virtual environment.
4. In the runtime directory, run `python -m pip install .`.
5. Extract `iran-legal-agent-chatgpt-bridge-v0.1.0-rc1.zip` into another directory.
6. In the bridge directory, run `python -m pip install .`.
7. Set `IRAN_LEGAL_RUNTIME_ROOT` to the extracted runtime and `IRAN_LEGAL_DATA_ROOT` to a new private, non-source directory.
8. Leave `IRAN_LEGAL_MODEL_PROVIDER=none` and official-source adapter variables empty for baseline verification.
9. Run `legal-agent core verify` before starting the bridge.

Do not upload the source ZIP or development-evidence ZIP as Project knowledge. They contain implementation/evaluation material, not authoritative case evidence. Do not upload the runtime as a skill merely to simulate a live bridge.

## Local stdio verification

Start:

```bash
iran-legal-agent-mcp --runtime-root /private/runtime --data-root /private/data stdio
```

Send one JSON object per line. Stdout must contain MCP messages only:

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"local-check","version":"1"}}}
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
```

A `tools/call` notification without an ID is ignored; write operations require a request/response outcome. Stdio credentials, if ever needed, belong in the process environment and must not be sent as tool arguments or logged.

## Local HTTP verification

Use a strong temporary staging token and exact origins:

```bash
export IRAN_LEGAL_MCP_TOKEN='replace-with-a-strong-temporary-secret'
export IRAN_LEGAL_MCP_ALLOWED_ORIGINS='http://localhost'
iran-legal-agent-mcp --runtime-root /private/runtime --data-root /private/data http --host 127.0.0.1 --port 8770
```

The client must POST a JSON-RPC message to `/mcp`, send `Content-Type: application/json`, list both `application/json` and `text/event-stream` in `Accept`, use an allowed `Origin`, and send the negotiated `MCP-Protocol-Version` on subsequent requests. This RC1 returns one JSON response and does not create sessions or SSE streams. `GET /mcp` returns 405, which is the declared no-listening-stream behavior.

Keep it on loopback. A token is required by code for non-loopback binding, but that check alone does not make a public deployment safe.

## Production and ChatGPT prerequisites

Do not connect private legal data until all items below are independently accepted:

- Stable HTTPS `/mcp` endpoint with current Streamable HTTP behavior.
- Current OpenAI-compatible authentication and resource authorization; static bearer token is insufficient.
- Verified user identity, workspace policy, per-case ACL, revocation, and audit mapping.
- Exact Origin policy, host validation, rate limits, request ceilings, egress restrictions, and abuse monitoring.
- TLS/key/secret management, encrypted storage/backups, restore drill, incident response, retention/legal hold, and deletion governance.
- Iranian legal/privacy review for data transfers, provider terms, residency, and professional responsibility.
- Current OpenAI plugin metadata/tool review, accurate safety annotations, and no unsupported UI/action claims.
- Actual model evaluation with the chosen model ID/snapshot and current structured-output/tool behavior.
- Adapter-specific official-source acceptance before enabling source IDs/hosts.
- A new threat-model decision before adding any consequential external action.

## Live acceptance procedure

Follow the current OpenAI “connect and test your plugin” flow available to the target workspace; exact UI labels are intentionally not frozen in code. Record:

1. Workspace/organization identifier and administrator authorization.
2. Deployed endpoint version, certificate, authentication configuration, and code/package SHA-256.
3. Successful initialize and tools/list from the actual ChatGPT client.
4. A sanitized create-case → add-document → analyze → status/draft path.
5. Extra-property/schema rejection.
6. Wrong-case and unauthorized-user denial without disclosure.
7. Prompt injection stored as data, not executed.
8. Source-unavailable and budget-exhaustion behavior.
9. Confirmation that no tool/action represents filing, sending, signing, paying, Human approval, or live official-source validity.
10. Data retention/deletion/audit evidence and qualified security/privacy sign-off.

Only then may `ChatGPT Live Acceptance` move from Pending. Local MCP tests, a reachable URL, a screenshot, or an AI-authored statement are insufficient.

## Failure and rollback

If initialization, authorization, schema discovery, privacy controls, or case isolation fails, disconnect/disable the bridge and preserve the privacy-minimized incident evidence. Do not bypass the runtime by uploading source code or case databases into ChatGPT. Restore from a verified backup only after root-cause analysis; do not mutate or downgrade the protected RC2 core.
