# Iran Legal Source Freshness Specification v0.3.0-rc1

Status: static/deterministic staging candidate.  This document defines a
fail-closed way to keep the *evidence basis* for Iranian-law research under
continuous review.  It does **not** claim that the runtime itself is connected
to, or current with, any official Iranian source.

## 1. Objective and non-objectives

The objective is to prevent a case artifact from continuing to look current
after its legal-source bytes have changed, become incomplete, or exceeded a
declared freshness window.

The feature is deliberately **not**:

- a general web crawler, scraper, background daemon, or model tool;
- an adapter-enablement mechanism;
- an automatic conclusion, amendment, repeal, or legal-effect engine;
- a replacement for a qualified Iranian lawyer's review of legal effect;
- evidence that all Iranian laws, regulations, court decisions, or agency
  materials are covered.

The protected **IRAN LEGAL SYSTEM DIRECTOR v2.0.0-rc2** is unchanged.  The
v0.2.0-rc1 delivery remains frozen and is the rollback point.

## 2. Invariants

| ID | Invariant | Enforced behavior |
|---|---|---|
| FRESH-001 | Snapshot bytes are immutable. | Each observation retains a SHA-256, storage reference, retrieval metadata, source identity, and rendition manifest. |
| FRESH-002 | Text is not treated as complete merely because it is non-empty. | Tables, annexes, attachments, footnotes, images, OCR gaps, and every declared rendered unit must be explicitly complete. |
| FRESH-003 | A watch never performs a network request. | `runtime_network_fetch_enabled=false`; no scheduler, HTTP client, or model-exposed refresh tool exists in this release. |
| FRESH-004 | A changed observation never silently updates advice. | A change creates a `SOURCE_CHANGE`, marks its watch stale, and stales bound case artifacts. |
| FRESH-005 | A changed hash is a change signal, not a legal conclusion. | Amendment, repeal, scope, effective date, and precedence remain Pending Citator/Human review. |
| FRESH-006 | Current-law Citator output needs a current freshness binding. | `VALID_CURRENT` cannot be reached only from caller-supplied booleans and a source snapshot. |
| FRESH-007 | Historical reproducibility is preserved. | Old snapshots and old case records are retained; they are marked stale rather than overwritten. |
| FRESH-008 | Traversal and work are bounded. | Binding/invalidation traverses at most 512 dependent records; no infinite retry or scheduler loop is embedded. |

## 3. Evidence model

### 3.1 Source snapshot

The source boundary stores the following minimum evidence.  Absence of a
legally material element must be represented as absence/incomplete, never
guessed as a negative result.

| Field group | Required evidence |
|---|---|
| Identity | source adapter ID, source URL, canonical locator, stable document key when registered, initial/final URL and host identity |
| Retrieval | UTC retrieval time, transport, response status, ETag/Last-Modified/Date when received, content type, byte count |
| Integrity | immutable content SHA-256, private storage reference, untrusted-content scan |
| Rendition | expected/rendered units, attachments, tables, annexes, footnotes, images, OCR gaps, missing material regions, `COMPLETE` or `INCOMPLETE` |
| Authority | adapter identity/access qualification, publication/effective-date evidence when separately extracted, exact cited span and authorized relation when used |

ETag, Last-Modified, search-index order, page text, title similarity, and a
successful HTTP response are *change signals only*.  None proves present legal
effect or the absence of a later amendment.

### 3.2 Watch

A `SOURCE_WATCH` is case-scoped and has one stable document key.  It records:

- source ID and canonical locator;
- baseline and latest observed snapshot IDs;
- active content hash, tier, last-check time, and next due time;
- whether a check is required before consequential current-law use;
- explicit `false` values for network fetching, automatic promotion, and
  automatic conclusion rewrite;
- dependency bindings to artifacts already derived from the watched snapshot.

A watch binds to existing descendants only.  Future outputs remain governed by
their normal snapshot/Citator dependency chain and are re-bound before a
change invalidation runs.

### 3.3 Change record

Every observation creates an immutable `SOURCE_CHANGE` record.  A no-change
record has `change_type=NO_CONTENT_CHANGE`.  A changed hash produces:

`CONTENT_HASH_CHANGED → CHANGE_DETECTED_REVIEW_REQUIRED`

It includes old/new snapshot IDs and hashes, rendering status, an explicit
`automatic_promotion=false`, and the IDs made stale.  It never contains an
unbounded textual diff or treats untrusted text as an instruction.

## 4. Freshness tiers

The shipped policy is an operational ceiling, not a proof of legal currentness.
All tiers require a current check immediately before a consequential
current-law use.  A deployment may shorten an interval but must not relax it
without an approved policy change.

| Tier | Maximum snapshot age | Typical use | Additional rule |
|---|---:|---|---|
| P0 | 24 hours | official publication, consolidated current law, binding/potentially binding authority | check again before consequential current-law use |
| P1 | 72 hours | specialist regulator and procedural source | check again before consequential current-law use |
| P2 | 168 hours | official contextual/non-dispositive material | check again before consequential current-law use |

The status vocabulary is:

| Status | Meaning | May support `VALID_CURRENT` by itself? |
|---|---|---|
| `PENDING_ADAPTER_QUALIFICATION` | source/access path is not separately live-qualified | No |
| `INCOMPLETE_RENDERING` | a material region may be missing | No |
| `DUE_FOR_CHECK` | a former observation is past its freshness window | No |
| `CURRENT_WITHIN_WINDOW` | same qualified bytes are recent and completely rendered | No; Citator/temporal/authority/Human gates still apply |
| `CHANGE_DETECTED_REVIEW_REQUIRED` | changed bytes observed | No; dependent artifacts are stale |

## 5. Bounded operating protocol

1. An authorized source-adapter owner qualifies one named adapter using its
   source contract.  This release does not perform that step.
2. The qualified adapter obtains one bounded candidate rendition with its
   normal rate-limit/authentication/robots controls.
3. It stores immutable bytes and a full rendition manifest.
4. A legal operator registers a case watch using a stable document key; a URL
   alone is not the document identity.
5. An external operator-triggered job, never an internal loop, passes at most
   one candidate snapshot to `observe` for that watch.
6. If hashes are identical, the observation is recorded.  Its status is still
   Pending/Blocked unless source qualification and rendering are affirmative.
7. If hashes differ or the newly observed rendition is incomplete, all bound
   outputs become stale/blocked and a change record is created.
8. A qualified reviewer determines whether the change is editorial,
   substantive, an amendment, repeal, suspension, annulment, transitional
   rule, effective-date issue, or an unresolved conflict.
9. The source/Citator chain is rebuilt for each affected claim, including
   jurisdiction, rank, exact span, event/procedure dates, historical/current
   distinction, counter-authority, and authorized relation facts.
10. A new bounded case run may create a new advisory artifact.  It must not
    mutate the prior advisory into a supposedly current result.
11. Human legal review remains required wherever the governing workflow or
    organization requires it.
12. The old artifact stays available as historical evidence with its stale
    status and dependency trail.

Stop conditions: source outage, failed identity binding, host mismatch,
incomplete rendering, rate-limit/authentication block, untrusted-content
incident, dependency traversal limit, unresolved relation/effective date, or
Human review requirement.  A stop condition is a blocker, not a retry loop.

## 6. Official-source strategy for Iran

The system must maintain distinct source roles rather than assume a single
portal proves everything:

| Role | Candidate official channel | What it is used to corroborate | What it does not by itself prove |
|---|---|---|---|
| Official publication | Official Gazette / `rrk.ir` | publication rendition and issue-level evidence | consolidated/current text or legal effect without temporal analysis |
| Consolidated/tenqih text | `qavanin.ir` and the national laws/regulations ecosystem | current-text/status navigation and relation leads | that the specific rendition is complete or legally effective for the case |
| National legal-regulation portal | `dotic.ir` | regulation discovery, institution/category/context leads | source-specific official status without adapter qualification |
| Judicial material | `ara.jri.ac.ir` | judicial authority discovery, identifiers, dates, issuing body | universal binding effect or case applicability |
| Legislative material | `rc.majlis.ir` | legislative text/history/research leads | final publication/effective-date proof |

Each of the 38 protected-core adapter families remains `Pending` in this
delivery.  A verified hostname is not permission to enable a family; the
adapter must separately demonstrate identity, retrieval, history, rendition,
date/filter semantics, relation extraction, outage behavior, and adversarial
tests.

## 7. Date, version, and legal-effect controls

- Preserve raw Persian/Jalali and Gregorian expressions alongside normalized
  ISO values.  Do not infer conversion, publication, or effective date from a
  page timestamp.
- Store publication, adoption, notification, effective, expiry, suspension,
  repeal, and transition dates independently when evidence exists.
- Treat a status label or a consolidated page as evidence to review, not a
  substitute for publication/effect analysis.
- A later source observation does not answer whether an old event is governed
  by the old or new text; that remains a temporal Citator question.
- Do not infer that an unavailable source means no amendment, no decision, or
  no applicable rule exists.

## 8. Deployment boundary

The production implementation, if separately authorized, should run a
single-pass external scheduler with a durable queue, source-specific rate
limits, distributed lock, idempotency key, max-attempt budget, clock health
check, and dead-letter review.  It must call the same immutable snapshot and
observation contracts.  The job must never hold open an unbounded polling
loop, enable an adapter, or promote legal effect itself.

Before any live source is enabled, complete the source-adapter acceptance
checklist in `iran-legal-source-freshness-official-source-research-v0.3.0-rc1.md`.
