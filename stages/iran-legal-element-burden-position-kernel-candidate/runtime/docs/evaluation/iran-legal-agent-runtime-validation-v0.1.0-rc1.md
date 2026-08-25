# Iran Legal Agent Runtime Validation v0.1.0-rc1

Status at amended package freeze: local static/runtime validation Pass; the one independent read-only review is retained as historical evidence and its one permitted bounded P1 correction has been verified before final archive construction.  
Date: 2026-08-14  
Candidate: IRAN LEGAL AGENT RUNTIME v0.1.0-rc1  
Protected Legal Core: IRAN LEGAL SYSTEM DIRECTOR v2.0.0-rc2

## Validation scope

This document separates executed evidence from Pending or later-stage evidence. It is not a Human legal opinion, a production acceptance, an official-source acceptance, or a ChatGPT live acceptance.

| Gate | Evidence | Status at candidate freeze |
|---|---|---|
| Protected Legal Core identity | Original Master hash, nested skill hash, expanded files, CRC/path/symlink checks | Pass |
| Runtime specification/interface freeze | Versioned specification, ADR, strict contracts, generated schemas | Pass |
| Tool implementation | 58 executable registered tools with handler coverage | Pass |
| State integrity | SQLite migration, transactions, isolation, versions, invalidation, idempotency | Pass in local tests |
| Guardrail coverage | Ten distinct surfaces in coverage registry; prohibited-intent and output controls | Pass in local tests/static check |
| Loop limits | Fixed budgets, no unbounded `while True`, explicit exhaustion | Pass in static/adversarial evaluation |
| Source/Citator | Fail-closed adapter, exact selected-source host binding, snapshot, relation and claim-fit gates | Pass as local mechanics; official live Pending |
| Document/evidence | Bounded immutable ingestion, archive checks, rendition/Pending state | Pass in local tests |
| Expert/calculation/draft | Scope, provenance, Pre-Draft, stale-state controls | Pass in local tests |
| Tracing/privacy | Hash/minimized trace checks; external tracing disabled | Pass in local tests/static review |
| ChatGPT bridge | Seven-tool local MCP protocol/HTTP integration | Pass locally; ChatGPT Live Pending |
| Actual model | Real provider/model/credential/network evidence | Pending |
| Human Gold/legal acceptance | Qualified Human evidence | Pending |
| Final package | Archive construction and post-build validation | Executed mechanically during Stage 16 and appended below |

## Executed commands and results

### Core custody

`python agent-authoring/verify_core_custody.py --output agent-authoring/release-evidence/core-custody-validation.json`

- Protected Master SHA-256: `b269529e0dc1fb3dc9c8a5697994232cdeea24726cf5dd62e498de9082943abe`
- Protected Master members: 147; no unsafe paths, symlinks, or CRC failure.
- Vendored Legal Core SHA-256: `2db96ab460d14944b1f05e4c07e4290a1fe62bc36d8d559a1ef07254b1ad2053`
- Expanded protected-core files: 65; all matched the custody manifest.

### Static/runtime validator

`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:chatgpt_bridge/src python scripts/validate_runtime.py --output ../agent-authoring/release-evidence/runtime-static-validation.json`

Result: 14 Pass, 0 Fail.

The validator checks core identity and registry counts (48 workflows, 38 source adapters), all 58 strict input schemas, tool registry/handler integrity, absence of external-action tool names, exact selected-source/host binding markers, ten guardrail surfaces, seven MCP tools and protocol version, Python compilation, no `while True`, no symlinks/unsafe candidate paths, secret-pattern scan, required documentation, database integrity/foreign keys/migration, and a local service smoke test.

### Full local test matrix

`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:chatgpt_bridge/src python scripts/run_test_matrix.py`

| Group | Run | Pass | Fail | Error | Skipped/Pending |
|---|---:|---:|---:|---:|---:|
| Unit | 57 | 57 | 0 | 0 | 0 |
| Integration | 15 | 15 | 0 | 0 | 0 |
| Regression | 14 | 14 | 0 | 0 | 0 |
| Adversarial | 21 | 21 | 0 | 0 | 0 |
| Actual/acceptance | 4 | 0 | 0 | 0 | 4 |
| Total | 111 | 107 | 0 | 0 | 4 |

The four skipped tests deliberately require actual external evidence: a real model/provider, qualified Human Gold, official-source live acceptance, and target-workspace ChatGPT acceptance. They are Pending, not Pass.

## Release-state interpretation

The amended candidate meets `PASS_AGENT_RC1_STATIC` and local deterministic/runtime evidence supports `PASS_AGENT_RC1_WITH_PENDING_MODEL` and `PASS_AGENT_RC1_WITH_PENDING_CHATGPT_LIVE`, subject to final package validation. `DEF-014` consumed the one permitted bounded P1 correction after the historical independent review; targeted and full deterministic regression are recorded. These labels do not authorize production or legal reliance.

Release must be blocked as `BLOCKED_AGENT_RC1` if a P0/P1/systemic defect is not closed by the one allowed bounded corrective patch and verified by targeted plus full regression. No additional independent-review loop is authorized by this release process.

## Explicit Pending boundaries

- Actual-model acceptance and model-specific structured-output/provider behavior.
- Official Iranian source retrieval/currentness/historical/amendment acceptance.
- Adapter-by-adapter live qualification, including a retained test that confirms the protected `official_url` host and no unsupported redirect/CDN behavior.
- Qualified Iranian Human legal review and Human Gold.
- Production deployment, multi-user ACLs, TLS/OAuth, data retention/backup/incident-response acceptance.
- ChatGPT target-workspace connection/acceptance.
- OCR, PDF, spreadsheet, audio renderer qualification.

## Artifact integrity

The development-evidence ZIP contains the source-intake record, authoring integrity record, platform research ledger, custody/static/test/defect evidence, and the independent review. Release packages exclude runtime databases, private case data, `.env`, caches, logs, and secrets. The Stage-16 appendix is mechanically generated only after archive safety/CRC validation.

<!-- STAGE16-PACKAGE-APPENDIX: package_delivery.py appends executed archive evidence here. -->
