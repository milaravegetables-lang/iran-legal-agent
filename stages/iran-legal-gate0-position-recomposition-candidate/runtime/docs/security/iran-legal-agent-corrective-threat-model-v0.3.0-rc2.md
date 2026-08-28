# Corrective threat-model delta — v0.3.0-rc2

| Threat | Control | Failure state |
|---|---|---|
| Expired watch remains apparently current | Trusted read-time reconciliation plus atomic descendant invalidation | `DUE_FOR_CHECK` / `PENDING`; dependent `STALE` |
| Caller supplies a future observation | Retrieval-bound timestamp, 300-second future-skew ceiling, monotonic guard | `SOURCE_FRESHNESS_TIME_UNTRUSTED` or `SOURCE_FRESHNESS_TIME_ROLLBACK` |
| Same-host document substitution | Strict exact document-identity schema and hash | `SOURCE_DOCUMENT_IDENTITY_MISMATCH` |
| Equal bytes borrow another document's proof | Exact identity plus observed-snapshot lineage membership | no current freshness binding |
| Duplicate watches create graph cycles | Database unique index plus idempotent atomic registration | existing watch returned or conflict |
| Crash after invalidation but before change record | One SQLite `BEGIN IMMEDIATE` transaction | complete rollback |
| Schema-hash check mistaken for conformance | Strict runtime projections validated against protected schemas | fail closed on unknown/missing/const mismatch |
| Environment flag self-qualifies a live source | Source-specific expiring acceptance artifact and out-of-band SHA-256 pin | runtime access `PENDING` |
| HTTP success promotes law or conclusion | Transport success is never a legal-effect gate | `PENDING` / Human and Citator gates remain |

No control in this delta authorizes deployment, court action, live scheduling, domain expansion, or automatic legal judgment.

