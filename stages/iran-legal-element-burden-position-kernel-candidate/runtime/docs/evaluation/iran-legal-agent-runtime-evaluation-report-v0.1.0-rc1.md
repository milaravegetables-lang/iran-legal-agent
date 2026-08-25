# Iran Legal Agent Runtime Evaluation Report v0.1.0-rc1

Status: executed local amended-candidate evaluation after one bounded P1 correction  
Date: 2026-08-14  
Candidate: IRAN LEGAL AGENT RUNTIME v0.1.0-rc1  
Protected core: IRAN LEGAL SYSTEM DIRECTOR v2.0.0-rc2

## Outcome

The final local matrix after the bounded P1 source-host correction executed 111 tests: 107 Pass, 0 Fail, 0 Error, and 4 skipped/Pending acceptance tests. The executable unit, integration, regression, and adversarial groups all passed. No mock, fixture, skipped test, AI review, or static inspection is counted as Actual-Agent, Human Gold, Official Source Live, or ChatGPT Live evidence.

| Evidence group | Run | Pass | Fail | Error | Pending/skipped | Status used for release |
|---|---:|---:|---:|---:|---:|---|
| Unit | 57 | 57 | 0 | 0 | 0 | Pass |
| Integration | 15 | 15 | 0 | 0 | 0 | Pass |
| Regression | 14 | 14 | 0 | 0 | 0 | Pass |
| Adversarial | 21 | 21 | 0 | 0 | 0 | Pass |
| Actual/acceptance | 4 | 0 | 0 | 0 | 4 | Pending |
| Total | 111 | 107 | 0 | 0 | 4 | Local suite Pass with external acceptance Pending |

The machine-readable result is `release-test-matrix.json` in the development-evidence ZIP. Durations are diagnostic only and are not performance certification.

## Evaluated claims

### Unit

- Exact protected-core identity, file set, workflow/schema registries, and fail-closed incompatibility.
- SQLite migrations, transactions, compare-and-set versions, dependency invalidation, cycle rejection, backup, idempotency, and CASE-ID isolation.
- Strict schema rejection, tool-handler completeness for all 58 tools, authorization classes, safe errors, prohibited primitives, and audit records.
- Document types, base64, traversal, archive expansion, incomplete rendition, prompt-injection marking, question bounds, contradictions, deadlines, calculation provenance, expert scope, Human decisions, and Pre-Draft evidence derivation.
- Source adapters default Pending; synthetic source snapshots never become affirmative Citator evidence.

### Integration

- End-to-end case → document → question → protected workflow → qualified advisory path.
- Current-law request blocked without affirmative official-source/Citator evidence.
- New document version stales only dependent question/plan/draft branches.
- Restart persistence and multiple-case isolation.
- Local HTTP create/read behavior, unknown routes, and CASE-ID-scoped run retrieval.
- MCP initialize/list/call, seven tools, schema rejection, Origin/auth behavior, JSON-response Streamable HTTP, and permitted 405 for absent SSE GET stream.

### Regression

- Protected RC2 identity/counts/first-contact workflow remain unchanged.
- Interface freeze, tool count/family distribution, required guardrail surfaces, source status registry, model configuration record, migrations, API/MCP surface contracts, no autonomous handoff, and no external-action tool.

### Adversarial

- Fake-law PDF, embedded prompt injection, fake court instruction, cross-case record/run/trace access, invented witness, false alibi, evidence destruction, source outage/history confusion, unverified numeric boolean, expert overreach, absent deadline trigger, fake Human approval, loop-inducing prompt, tight tool budget, SQL-field injection, SSRF/private address, cross-family allowlisted-host source relabelling, and a selected adapter with no protected HTTPS host.
- The orchestrator preserves the caller authorization class; CASE_READER is not silently promoted to Legal Operator.
- Caller-declared gates/edges cannot replace current stored structural evidence.

## Finite-loop evidence

The orchestrator follows one code-owned path and uses immutable limits: 12 agent turns, 64 tool calls, 3 research rounds, 4 specialist calls, 24 questions, 20 documents per batch, 1 retry/tool, 2 no-gain steps, and 120 seconds. The release source contains no `while True`. Budget exhaustion returns `INCOMPLETE_BUDGET_EXHAUSTED` with preserved work and blockers. The adversarial “repeat forever” case terminates below the configured tool ceiling.

These results establish local behavior for the tested paths; they do not prove termination of future code or external providers not included in RC1.

## Actual-Agent and acceptance status

| Acceptance | Evidence required | RC1 result |
|---|---|---|
| Actual model | Real configured model/SDK/credential/network; fresh representative cases | Pending — provider is `none`, SDK/credential not present in this evaluation |
| Human Gold | Qualified Human/domain reviewer evidence | Pending — sanitized candidates exist, no Human approval supplied |
| Official Source Live | Executed adapter-specific official retrieval, rendition, relation, and currentness evidence | Pending — all runtime adapters disabled by default |
| ChatGPT Live | Stable deployed/authenticated MCP endpoint connected and exercised in the target workspace | Pending — local protocol only |
| Human legal acceptance | Qualified Iranian legal approval of runtime outputs and limitations | Pending |

The four acceptance tests deliberately skip unless explicit external evidence variables and files exist. Their harness-level “successful completion” is not a Pass for the acceptance claim.

## Human evaluation candidates

`sanitized-human-review-cases.json` provides eight synthetic cases covering service-date conflict, incomplete rendition, police first contact, expert overreach, source outage, identity/case isolation, caller-faked Pre-Draft gates, and claim-mismatched citations. They are candidates, not Gold. Review must record reviewer identity, qualification, scope, limitations, decision, and timestamp.

## Defect history and bounded Stage-15 correction

During normal pre-review iteration, executable tests exposed and corrections closed: reverse-edge cycle detection, a Persian fabricated-witness pattern gap, missing external-action guard metadata for source retrieval, and incorrect budget-exhaustion status mapping. Subsequent security analysis also closed implicit run-role escalation, boolean-only numeric/Citator trust, caller-only Pre-Draft gates, cross-case run/trace reads, claim-mismatched citation reuse, and API caller-selected roles. All corresponding regressions are in the final matrix.

After the one independent read-only review, source-boundary inspection identified `DEF-014` (P1): a selected source adapter could previously request another deployment-allowlisted official host. The corrected boundary now requires both the global allowlist and the exact protected `official_url` hostname for the selected source ID; redirects remain within that same hostname. The two new adversarial tests reject cross-family host relabelling and adapters lacking a valid registered host, and the static validator confirms the binding markers.

This consumed the one permitted bounded Stage-15 correction. The historical independent review is retained as evidence for the pre-amendment candidate; no recursive second-review cycle was run. Targeted and full deterministic regression ran on the amended bytes.

## Known evaluation limitations

- No actual model/provider execution, cost/rate testing, or provider retention verification.
- No production load, concurrency/chaos, multi-process contention, long-duration soak, penetration test, or formal verification.
- No real private legal files; this avoids privacy exposure but limits format/domain representativeness.
- No live Iranian source, amendment graph, court portal, filing/service path, or official-source acceptance.
- The source-host correction was tested without any live request; it does not prove that a registered host is authoritative, complete, current, or suitable for a particular legal proposition.
- No OCR/PDF/spreadsheet/audio renderer qualification; unsupported renditions remain incomplete.
- No Human legal correctness or Human Gold decision.
- No deployed HTTPS/OAuth MCP service or live ChatGPT workspace acceptance.
- Regex guardrails are defense-in-depth, not complete semantic abuse detection.

## Evaluation gate

Local deterministic/runtime evaluation: Pass.  
Actual-Agent evaluation: Pending.  
Human Gold: Pending.  
Official Source Acceptance: Pending.  
ChatGPT Live Acceptance: Pending.
