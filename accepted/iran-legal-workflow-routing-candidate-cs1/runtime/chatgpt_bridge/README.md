# Iran Legal Agent ChatGPT MCP Bridge v0.1.0-rc1

This package exposes seven high-level advisory operations through MCP JSON-RPC 2.0. It supports newline-delimited stdio and JSON-response Streamable HTTP on `/mcp`. It exposes no raw database, filesystem, network, credential, filing, sending, signing, payment, or external-action primitive.

Local protocol validation does **not** mean it is installed in ChatGPT. Production ChatGPT use requires a stable HTTPS Streamable HTTP endpoint, authentication/authorization, exact Origin policy, private-data controls, target-workspace connection and actual Live acceptance under current OpenAI plugin/MCP requirements.

```bash
# Runtime package must be installed/configured first.
iran-legal-agent-mcp stdio
iran-legal-agent-mcp http --host 127.0.0.1 --port 8770
```

Protocol version implemented: `2025-11-25`; compatibility requests for `2025-06-18` and `2025-03-26` are accepted. This implementation is stateless and does not offer server-initiated SSE; `GET /mcp` returns 405 as permitted for servers without an SSE listening stream.
