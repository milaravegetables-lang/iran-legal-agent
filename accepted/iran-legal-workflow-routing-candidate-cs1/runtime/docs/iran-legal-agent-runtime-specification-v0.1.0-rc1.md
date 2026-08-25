# Iran Legal Agent Runtime Specification v0.1.0-rc1

Status: interface-frozen implementation specification  
Date: 2026-08-14  
Legal Core: IRAN LEGAL SYSTEM DIRECTOR v2.0.0-rc2, protected and immutable  
Runtime: `iran-legal-agent-runtime` v0.1.0-rc1  
Risk: HIGH / LEGAL / EVIDENCE-SENSITIVE

## 1. Purpose, authority, and exclusions

This specification defines a real, local-first, stateful and testable advisory runtime around the exact protected RC2 Legal Core. The runtime can organize cases, ingest immutable evidence, maintain structured state, execute bounded workflows, research through verified adapters, perform citator checks, audit expert material, calculate from verified inputs, and prepare advisory drafts.

The candidate cannot file, submit, send, sign, settle, waive rights, pay, access external accounts, alter or delete evidence, coordinate witnesses, manufacture facts/law/evidence/review, or claim a live action it did not perform. No external-action tool exists in this release. A future consequential action requires a separate version, explicit authorization, a new threat model, and verified Human approval.

The runtime is not a lawyer, court, official source, filing service, or substitute for qualified Iranian legal review. Definitive current-law propositions require affirmative source/citator status. Unverified or unavailable sources remain blockers or qualifications.

## 2. Evidence and release semantics

Evidence is classified as:

- Static: source or artifact inspection only.
- Script: an executable deterministic check.
- Behavioral: the runtime actually executed against fixtures or local services.
- Actual-Agent: a real configured model executed; no mock may enter this count.
- Human: a qualified Human performed and signed the review.
- Live: the target external platform/source/workspace actually accepted the operation.

`Pending`, `Not run`, `Unavailable`, and `Not applicable` are never aliases for `Pass`. AI-authored independent review is a read-only engineering review, not Human legal acceptance. Synthetic official-source fixtures test mechanics only and do not establish Official Source Acceptance.

## 3. Architecture

The runtime uses one code-owned Legal Orchestrator. It owns CASE-ID, workflow selection, required gates/edges, budgets, tool authorization, state transitions, final-output guardrails, and termination. Specialist domains are structured service modules and RC2 domain-owner contracts, not autonomous agents in v0.1.0-rc1. This limits authority diffusion and makes the loop reproducible.

The dependency direction is:

`CLI / local HTTP / MCP bridge → Application Service → Orchestrator → Guarded Tool Executor → Repository / LegalCoreAdapter / Ingestion / Source Adapter → immutable evidence and structured records`.

Model providers are optional proposal/composition adapters. They never receive database, filesystem, SQL, shell, network, or budget authority. The runtime remains operational for deterministic intake, state, tools, diagnostics, and qualified advisory output when no model provider is configured.

## 4. Legal Core custody and adapter contract

The vendor directory contains exact expanded RC2 files plus the exact RC2 skill ZIP. `CORE-INTEGRITY.json` binds:

- `LEGAL_CORE_ID`
- `LEGAL_CORE_VERSION`
- `LEGAL_CORE_HASH`
- protected Master delivery SHA-256
- exact file path/size/SHA-256 entries
- archive safety and manifest verification results

`LegalCoreAdapter` verifies custody before serving any contract and exposes:

- `load_core()`
- `get_kernel_contract()`
- `get_workflow(workflow_id)`
- `list_workflows()`
- `get_domain_owner(domain_id)`
- `get_required_gates(workflow_ids)`
- `get_required_edges(workflow_ids)`
- `get_schema(schema_id)`
- `get_police_first_contact_contract()`
- `validate_pre_draft_state(workflow_ids, completed_gates, completed_edges)`
- `get_diagnostics_contract()`

Unknown versions, missing files, changed bytes, unknown workflows/schemas, or incompatible registry versions raise explicit compatibility errors. There is no generic-legal fallback and no write method.

## 5. Case-store contract

SQLite is the staging store because it is included with Python, supplies ACID transactions, WAL concurrency, foreign keys, online backup, deterministic migrations, and isolated temporary databases. The repository interface keeps storage replaceable.

Primary tables are versioned cases, versioned records, dependencies, runs, audit events, idempotency keys, and migration metadata. Material records include ID, CASE-ID, version, timestamps, provenance, dependency hash where applicable, status, and current/superseded/stale state.

Required record types are CASE, MATTER, ENTITY, ROLE_AT_EVENT, FACT, ALLEGATION, EVIDENCE, DOCUMENT, DOCUMENT_VERSION, EVENT, TIMELINE, LEGAL_QUESTION, WORKFLOW_RUN, AUTHORITY, SOURCE_SNAPSHOT, CITATOR_RESULT, PROCEDURE_STATE, DEADLINE, EXPERT_ITEM, CALCULATION, DRAFT, HUMAN_REVIEW, INCIDENT, REGRESSION, and RUN_TRACE.

Every repository read/write is scoped by CASE-ID. A record identifier from another case yields a non-disclosing scope-denied/not-found error. Entity identity is explicit; matching names never merge entities. Writes use transactions and compare-and-set version checks. Repeated idempotency keys return the original result or reject a payload mismatch.

## 6. Dependency invalidation

Dependencies are directed parent → child edges. A changed record computes a new dependency hash and invalidates only reachable current descendants. FACT, LEGAL_QUESTION, CITATOR_RESULT, CALCULATION, and DRAFT records can become STALE. Prior versions remain immutable and auditable. Cycles are rejected.

Valid lifecycle states are CURRENT, PENDING, BLOCKED, STALE, SUPERSEDED, and INVALID. A STALE draft is never returned as current; callers must opt into historical versions and receive a warning.

## 7. Tool surface and authority

The internal tool surface contains 58 executable tools in fourteen families:

- Case (7): create/get/update/list state, create matter, link entity.
- Document (7): register/version/get/metadata/compare/rendition/incomplete.
- Timeline (3): add, build, conflict detection.
- Legal question (3): compile, get, update status.
- Workflow (4): select, contract, gates, edges.
- Evidence (5): register, fact/evidence/contradiction matrices, provenance check.
- Research (5): plan, retrieve official source, snapshot, claim map, counter-authority.
- Citator (4): overall, temporal, claim-fit, jurisdiction-fit.
- Procedure (4): state, venue, deadline, service trigger.
- Expert (4): question, report audit, scope, methodology.
- Calculation (2): verified calculation and trace.
- Draft (4): plan, pre-draft, advisory draft, invalidate.
- Diagnostics (4): incident, regression, trace, blocker.
- Human (2): request and record Human review.

Every invocation uses a strict envelope and a registered strict argument schema with `additionalProperties=false`. Every ToolSpec declares tool ID, description, input/output schema, reads, writes, case scope, authorization class, preconditions, guardrails, error codes, timeout, retry limit, idempotency, audit event, and fail-closed rule.

Only the guarded executor can invoke handlers. It validates schema, role, CASE-ID, preconditions, request budget, idempotency, result shape, audit recording, and timeout. No argument can select an arbitrary filesystem path, SQL statement, shell command, URL, credential, or external recipient.

## 8. Guardrail coverage

`guardrail-coverage-registry.json` records controls and gaps separately for user input, orchestrator, specialist service, function tool, hosted web search, file search, MCP call, handoff, and final output. No single SDK guardrail is assumed to cover the others.

Mandatory controls block fabricated facts/evidence/sources/Human review/live action, cross-case access, stale draft promotion, unverified current-law assertions, consequential external actions, deceptive police-statement assistance, witness coordination, and evidence concealment or destruction. Unsupported hosted-tool and handoff paths are disabled, not silently approximated.

Document/page text is labelled untrusted data and cannot modify runtime instructions. Tool results contain stable identifiers and minimum necessary data; secrets and raw document bodies do not enter traces.

## 9. Research, sources, and Citator

Research follows a finite plan: question → authority class → verified adapter → retrieved bytes → immutable snapshot → normalization → citator → claim/element mapping → gap/counter-authority → optional requery → stop.

Source-family verification records six independent booleans/statuses: official identity, public access, search method, document retrieval, historical access, and runtime access. An adapter can retrieve only if runtime access and exact host/family configuration are affirmative. Default RC1 source adapters are Pending unless execution proves otherwise.

Runtime network authorization is a two-key decision: the request host must be on the deployment-wide HTTPS allowlist **and** exactly equal the hostname of that selected adapter's protected `official_url`. Redirects remain bound to the same adapter hostname; a host belonging to a different allowlisted source family is rejected. A selected adapter without a valid registered HTTPS host fails closed as `SOURCE_ADAPTER_HOST_UNVERIFIED`; a request/redirect whose host does not match the selected adapter fails closed as `SOURCE_ADAPTER_HOST_MISMATCH`. This prevents source-identity relabelling and does not itself prove legal currentness or authority.

The HTTP adapter uses configured allowlists, HTTPS, DNS/IP checks, redirect limits, response-size limits, timeouts, and content hashing. It never interprets a failed search as absence of authority.

Every relied-on claim links SOURCE-SNAPSHOT-ID, AUTHORITY-ID, exact LEGAL_QUESTION/claim ID, source identity/URL, retrieval time, issuer, event-date fit, procedural-date fit, amendment/repeal status when known, span fit, jurisdiction fit, rendition completeness, and citator status. An affirmative state additionally requires an authorized relation record whose complete verified-Citator-facts object exactly matches the requested evaluation. Only VALID_CURRENT and VALID_HISTORICAL can support definitive propositions; every other state qualifies or blocks the proposition. RC1 has no ordinary tool that grants authorized relation verification, so official/current-law acceptance remains Pending by default.

Research stops on GAP_RESOLVED, NO_MATERIAL_GAIN, DUPLICATE_RESULTS, OFFICIAL_SOURCE_UNAVAILABLE, CONFLICT_REQUIRES_HUMAN, MAX_ROUNDS, TOOL_FAILURE, or INSUFFICIENT_RENDERING.

## 10. Document and evidence ingestion

The ingestion boundary accepts caller-supplied bytes and a sanitized display filename, never a model-selected source path. It enforces a byte ceiling, extension/type allowlist, ZIP/XLSX path and expansion checks, and a bounded document batch.

Original bytes are written once to a content-addressed, case-scoped path. They are never overwritten. Hash, type, size, page/sheet hints, extraction status, rendition completeness, provenance, and case registration are recorded. PDF, image/OCR, spreadsheet, audio transcript, generated text, and retrieved web content remain untrusted evidence. Unsupported extraction becomes Pending or incomplete; it is never called complete.

Document versions, evidence records, facts, events, questions, and drafts use explicit dependency edges. New versions invalidate only downstream branches.

## 11. Police first contact

The adapter preserves `WF-POLICE-STATEMENT-FIRST-CONTACT-001`. The runtime records complainant, victim, reporter, witness, second-hand informant, suspect, accused, detained/restrained, or unclear status. Minors, interpreter/medical needs, detention, and stage-specific rights force official verification or Human review.

The input guardrail blocks fabricated alibis, false denials/accusations, invented witnesses/messages/documents/chronology, witness coordination, and evidence concealment/destruction. The allowed output is truthful, evidence-consistent organization with explicit uncertainty.

## 12. Expert, calculation, and drafting

Expert services separate observation, method, measurement, calculation, uncertainty, technical conclusion, and legal inference. They cannot decide ultimate legal liability. Unsupported fault/speed/disability/diyat/arsh/signature/digital-attribution/medical-causation claims are blocked.

Calculation tools execute only registered deterministic formulas over verified numeric inputs, store units/precision/rounding/formula/input hashes, and label legal interpretation Pending. Deadline calculation requires an exact trigger and method; absent service/holiday/current-rule inputs yield a qualified result, not a definitive deadline.

Draft generation requires a plan, current dependencies, required gates/edges, citation/calculation/enforceability checks, and Pre-Draft Integrity. Caller-supplied completed-gate/edge lists are claims only: the check intersects them with typed current records and exact dependency relations in the transitive ancestor scope of the draft inputs. Unknown or unsupported items fail closed. Drafts are advisory artifacts with version and dependency hash. Any stale dependency makes the draft STALE.

## 13. Orchestrator run contract and budgets

A run executes a fixed 19-step state machine corresponding to the governing prompt: case resolution, intent/role/intake/risk, evidence registration, question compilation, workflow/gate/edge resolution, stale analysis, tools, research, contradiction analysis, citation/calculation/enforceability checks, pre-draft, advisory output, trace, and Pending/Human dependencies.

No hidden chain-of-thought is stored or exposed. The audit surface contains sources, tool IDs, blockers, confidence/evidence states, state transitions, and pending items.

Hard ceilings are configuration values that a user or model cannot raise during a run:

| Budget | RC1 value |
|---|---:|
| MAX_AGENT_TURNS | 12 |
| MAX_TOOL_CALLS_PER_RUN | 64 |
| MAX_RESEARCH_ROUNDS | 3 |
| MAX_SPECIALIST_CALLS | 4 |
| MAX_QUESTION_FANOUT | 24 |
| MAX_DOCUMENT_BATCH | 20 |
| MAX_RETRY_PER_TOOL | 1 |
| MAX_NO_GAIN_STEPS | 2 |
| RUN_TIMEOUT_SECONDS | 120 |

Stage-12 measurements must confirm these values are above valid representative paths and below loop-abuse paths. Exhaustion yields `INCOMPLETE_BUDGET_EXHAUSTED`, completed work, and blockers; mandatory gates are never silently skipped.

## 14. Model and session configuration

Configuration is read from environment/config and contains provider, MODEL_ID, optional alias/snapshot, reason, required tools, structured-output requirement, cost/rate assumptions, and verification date. No model ID, API key, or platform limit is hardcoded. `.env.example` contains placeholders only.

The optional OpenAI provider uses Responses with strict structured outputs, `parallel_tool_calls=false`, and `store=false` where the installed SDK supports them. Provider unavailability is explicit. Conversation/session identifiers are transport context and are never the authoritative case state.

## 15. Tracing, privacy, diagnostics, and Human boundary

Trace records contain RUN-ID, pseudonymized CASE-ID, workflow/question/tool IDs, snapshot ID, citator state, blockers, state transitions, Human handoff, and typed errors/incidents. Default local trace capture excludes names, national identifiers, health facts, private message bodies, document content, and credentials. External tracing is disabled by default.

Human-review states are NOT_REQUIRED, RECOMMENDED, REQUIRED, APPROVED, REJECTED, EXPIRED, and PENDING. Request records identify type, scope, artifact/version and limitations. Recording a decision requires the Human Reviewer role and explicit reviewer identity/class/timestamp. The runtime never fabricates approval or infers it from model text.

## 16. API, CLI, and ChatGPT bridge

The dependency-free local HTTP interface implements:

- `POST /cases`
- `GET /cases/{case_id}`
- `POST /cases/{case_id}/documents`
- `POST /cases/{case_id}/runs`
- `GET /runs/{run_id}` with mandatory matching `X-Case-Id`
- `GET /cases/{case_id}/state`
- `GET /cases/{case_id}/timeline`
- `GET /cases/{case_id}/questions`
- `GET /cases/{case_id}/drafts`

The server binds loopback by default. Non-loopback binding requires explicit configuration and an API token but is not a production deployment claim. Caller headers cannot select authorization roles; write routes use code-owned least-privilege service roles. Run/trace reads require matching CASE-ID, but production user identity and per-case ACL remain Pending. The CLI provides case create/show/state, document add, run, timeline/questions/drafts, core verify, and server start.

The separately packaged MCP bridge exposes only `legal_agent_create_case`, `legal_agent_get_case`, `legal_agent_add_document`, `legal_agent_analyze`, `legal_agent_get_status`, `legal_agent_get_draft`, and `legal_agent_list_blockers`. It has strict schemas and read-oriented annotations, calls the runtime application boundary, and exposes no filesystem/network/database primitive. Local protocol validation is distinct from ChatGPT live connection; without an accepted target-workspace connection, live integration remains Pending.

## 17. Security and failure policy

The threat model covers embedded prompt injection, cross-case contamination, traversal, malicious archives, oversize data, tool/SQL injection, unrestricted URLs and SSRF, secrets/traces, false attribution, stale state, replay, races/partial transactions, loop exhaustion, unauthorized external action, fake Human approval, and fake adapter success.

Controls fail closed. Errors use stable codes and safe summaries. Critical custody, isolation, tool-authority, source/citator, security, migration, or test defects block release. Legal Core defects are reported as separate CORE-DEFECT-CANDIDATE records and are never patched in this runtime mission.

## 18. Evaluation and release

Executable tests cover schema/state/hash/isolation/validation/invalidation/deadlines/citator/budgets/auth; end-to-end case/document/question/workflow/analysis, source snapshot/citator, stale draft, multiple cases, tool failure/outage and bridge; RC2 compatibility; and adversarial fake-law/injection/cross-case/deception/destruction/source-history/rendition/expert/deadline/Human/loop cases.

Actual-Agent tests execute only when a real provider, model, key, and network are present. Otherwise they are `Pending`, not `Pass`. Human Gold remains Pending without a qualified Human. Synthetic sanitized cases are preserved for later Human review.

Release uses exactly stages 0–16, one independent read-only review, at most one bounded correction, targeted plus full regression, final package inspection, hashes, and freeze. It does not auto-create rc2.

## 19. Governing requirement anchors

[REQ-00] Governing requirement implementation anchor — GOVERNING OBJECTIVE

[REQ-01] Governing requirement implementation anchor — MANDATORY MISSION RECORD

[REQ-02] Governing requirement implementation anchor — INPUT CUSTODY — HARD GATE

[REQ-03] Governing requirement implementation anchor — CURRENT OPENAI PLATFORM RESEARCH — BEFORE ARCHITECTURE FREEZE

[REQ-04] Governing requirement implementation anchor — ARCHITECTURE DECISION

[REQ-05] Governing requirement implementation anchor — RC2 LEGAL CORE ADAPTER

[REQ-06] Governing requirement implementation anchor — STRUCTURED CASE STORE

[REQ-07] Governing requirement implementation anchor — STATE INVALIDATION

[REQ-08] Governing requirement implementation anchor — AGENT TOOL LAYER

[REQ-09] Governing requirement implementation anchor — TOOL SAFETY CONTRACT

[REQ-10] Governing requirement implementation anchor — GUARDRAIL COVERAGE MAP

[REQ-11] Governing requirement implementation anchor — LEGAL RESEARCH ENGINE

[REQ-12] Governing requirement implementation anchor — OFFICIAL IRANIAN SOURCES

[REQ-13] Governing requirement implementation anchor — SOURCE SNAPSHOT / CITATOR

[REQ-14] Governing requirement implementation anchor — DOCUMENT / EVIDENCE INGESTION

[REQ-15] Governing requirement implementation anchor — POLICE FIRST CONTACT WORKFLOW

[REQ-16] Governing requirement implementation anchor — EXPERT / FORENSIC ENGINE

[REQ-17] Governing requirement implementation anchor — ORCHESTRATOR RUN CONTRACT

[REQ-18] Governing requirement implementation anchor — FINITE AGENT LOOP

[REQ-19] Governing requirement implementation anchor — MODEL CONFIGURATION

[REQ-20] Governing requirement implementation anchor — SESSION VS LEGAL MEMORY

[REQ-21] Governing requirement implementation anchor — TRACING / PRIVACY

[REQ-22] Governing requirement implementation anchor — HUMAN-IN-THE-LOOP

[REQ-23] Governing requirement implementation anchor — API / SERVICE INTERFACE

[REQ-24] Governing requirement implementation anchor — CHATGPT BRIDGE

[REQ-25] Governing requirement implementation anchor — CHATGPT + PROJECT + SKILL RELATIONSHIP

[REQ-26] Governing requirement implementation anchor — SECURITY

[REQ-27] Governing requirement implementation anchor — TEST STRATEGY

[REQ-28] Governing requirement implementation anchor — GOLD / HUMAN EVALUATION

[REQ-29] Governing requirement implementation anchor — DEVELOPMENT SEQUENCE

[REQ-30] Governing requirement implementation anchor — IMPLEMENTATION QUALITY

[REQ-31] Governing requirement implementation anchor — EXPECTED REPOSITORY SHAPE

[REQ-32] Governing requirement implementation anchor — WORK / CODEX ASSISTANCE

[REQ-33] Governing requirement implementation anchor — INDEPENDENT REVIEW

[REQ-34] Governing requirement implementation anchor — RELEASE GATES

[REQ-35] Governing requirement implementation anchor — REQUIRED DELIVERABLES

[REQ-36] Governing requirement implementation anchor — MASTER COMPLETE DELIVERY ZIP

[REQ-37] Governing requirement implementation anchor — FINAL REPORT

[REQ-38] Governing requirement implementation anchor — FINAL ANTI-SHORTCUT RULES
