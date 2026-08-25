# Iran Legal Agent Runtime v0.3.0-rc2

This is a local-first, stateful advisory runtime around the immutable **IRAN LEGAL SYSTEM DIRECTOR v2.0.0-rc2**. It provides a verified LegalCoreAdapter, versioned SQLite case store, 58 guarded function tools, a bounded model planner → independent policy → protected executor loop when a provider is configured, evidence/document ingestion, source-snapshot/Citator mechanics, source-freshness watch/change/stale controls, privacy-minimized tracing, CLI, local HTTP API, and a separately packaged high-level MCP bridge.

It is not a filing system, a live court connector, or a substitute for a qualified Iranian lawyer. It cannot send, file, sign, pay, settle, waive rights, access an external account, alter evidence, or perform another consequential external action. Current-law propositions remain qualified unless affirmative official-source, complete-rendition, source-freshness, and Citator evidence exists.

## Quick local verification

```bash
python3 -m unittest discover -s tests -t . -v
PYTHONPATH=src python3 -m iran_legal_agent.cli core verify
PYTHONPATH=src python3 -m iran_legal_agent.cli --data-root ./private-data case create --title "Synthetic test case"
PYTHONPATH=src python3 -m iran_legal_agent.cli --data-root ./private-data source-freshness status CASE_ID
```

Use `python3 -m iran_legal_agent.cli --help` for the complete CLI. The server binds `127.0.0.1` by default. Do not expose it publicly without a separate production security review, authentication deployment, TLS, backup plan, and Live acceptance.

## Evidence status

- Protected RC2 custody: byte-verified.
- Local deterministic runtime/tests: evaluated in the delivery validation report.
- Actual model: Pending unless retained evidence shows a real configured provider/model run. The built-in deterministic test planner is not Actual-Model evidence.
- Official Iranian source live access: adapter-specific; default Pending.
- Source freshness: deterministic local watch/change/stale propagation only. It never fetches a source, starts a scheduler, enables an adapter, promotes legal effect, or rewrites an advisory automatically.
- Source-host binding: each enabled source ID is constrained to its own registered HTTPS official host; cross-family allowlisted URLs fail closed.
- Human legal acceptance: Pending.
- ChatGPT live integration: Pending unless the target workspace actually accepts the bridge.

Start with `docs/iran-legal-agent-corrective-release-v0.3.0-rc2.md`, `docs/iran-legal-agent-known-limitations-v0.3.0-rc2.md`, `docs/iran-legal-agent-runtime-migration-v0.3.0-rc1-to-v0.3.0-rc2.md`, and `docs/security/iran-legal-agent-corrective-threat-model-v0.3.0-rc2.md`. Historical rc1 specifications remain preserved as baseline records.

For the amended RC1 package, read `docs/security/iran-legal-agent-runtime-p1-source-host-binding-amendment.md` before configuring any source adapter.
