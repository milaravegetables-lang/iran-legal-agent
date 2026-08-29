# STAGE CONTRACT — IRAN-LEGAL-INTELLIGENT-CASE-INGEST-001

Mode: Apply
Attempt: Original
Baseline: `bb3e7b49912bbd6bb7e3081bcc5bdfac5d1df9e7`
Parent objective: professional private-case intake and continuous Iran Legal roadmap.

## One highest-priority blocker
The private Case Vault can snapshot and verify INBOX evidence, but it does not yet provide a deterministic, auditable ingest transaction that turns an agent-reviewed file into a named/archive-numbered case workspace, categorized immutable document storage, provenance-bound client statements, and a clean processed/unresolved intake queue.

## Scope
- Add an Intelligent Case Ingest contract and deterministic commit API.
- Assign human archive numbers independently from machine `case_id` values.
- Create a professional categorized workspace for new-format cases.
- Copy only authenticated snapshot bytes into the selected case/document category.
- Record document classification, source provenance, and ingest receipt.
- Store client/opponent/witness/expert/court statements as attributed statements, never silently as established facts.
- Keep ambiguous assignment fail-closed as `UNRESOLVED`.
- Support moving successfully processed raw intake into a hash-bound `PROCESSED` queue without deleting evidence.

## Invariants
- Raw intake bytes are never deleted by ingest; processed movement is allowed only after snapshot/hash verification and is receipt-bound.
- Machine `case_id` remains stable and independent from user-facing archive number/name.
- Legacy cases remain read-only; this Stage does not migrate or rewrite them.
- Every categorized copy must hash-match the authenticated snapshot.
- `CLIENT_STATEMENT`, `OPPOSING_PARTY_STATEMENT`, `WITNESS_STATEMENT`, `EXPERT_OPINION`, and `COURT_FINDING` remain provenance labels; none is automatically promoted to an established fact.
- `UNRESOLVED` assignment must not create or mutate a case.

## Prohibitions
- No Protected Legal Core or Project Source mutation.
- No private case content in Git/test fixtures/evidence.
- No model/provider/network runtime dependency.
- No Criminal/Labor/Social-Security specialist mutation in this Stage.
- No destructive migration of existing private cases or existing INBOX contents during implementation.

## Acceptance
Focused ingest/archive/security tests PASS; full Director regression passes five consecutive runs on exact candidate; synthetic E2E proves new case, existing case, unresolved, category routing, statement provenance, archive-number uniqueness, processed queue and idempotency; real private vault receives read-only inventory/verification only; exact candidate passes independent review.
Rollback: revert only this Stage candidate; private existing records are not rewritten by rollout.
Stop: substantive reviewer FAIL permits at most one CS1; no third attempt.
