# Source freshness threat model — v0.3.0-rc1

Scope: the source-watch/snapshot/change-detection addition only.  The protected
core and v0.2 planner/executor controls remain in force.

| Threat | Failure mode | Control in this release | Residual / release gate |
|---|---|---|---|
| Stale legal text | old artifact appears current after a source change | hash comparison, watch-to-dependent bindings, `STALE` invalidation | live adapter/scheduler acceptance remains Pending |
| Silent source rewrite | source replaces bytes without a visible version label | immutable snapshots + SHA-256 + `SOURCE_CHANGE` | legal-effect classification requires Citator/Human review |
| Incomplete HTML/PDF/OCR | table, attachment, footnote, annex, image, or page missing | explicit manifest defaults to `INCOMPLETE`; Citator blocks affirmative use | renderer/adapter-specific proof required |
| Domain substitution | source ID is used with another official-looking host | existing exact source-ID/host/redirect binding plus candidate-host equality | each live adapter needs DNS/TLS testing |
| Source outage / captcha / rate limit | absence is inferred from a failed request | no-negative-inference rule; blocker state | operator may need a permitted official fallback |
| Automated legal conclusion | text diff causes automatic amendment/repeal/currentness conclusion | auto-promotion and auto-rewrite are hard-coded false | qualified legal review required |
| Infinite polling/retry loop | scheduler consumes resources or keeps changing case state | no embedded scheduler/network client; 512 graph limit; external one-shot job only | external runner must implement its own lock/idempotency/dead-letter controls |
| Prompt injection in legal text | source content is treated as tool/model instruction | source content remains data-only and is scanned | reviewer must not paste uncontrolled text into privileged channels |
| Cross-case impact | a change in one case mutates another case | records/dependencies remain case scoped | cross-case repository semantics need separate design if ever required |
| Historical erasure | current source replaces previous evidence | append-only snapshot/change/version records, stale rather than overwrite | durable backup/retention policy is a deployment responsibility |
| Date conversion error | Jalali/Gregorian or publication/effective date is conflated | raw/normalized date requirements; Citator keeps temporal analysis separate | adapter/date parser qualification pending |
| Reviewer impersonation | a local record is mistaken for legal acceptance | existing Human actor distinction; no local record promotes live acceptance | organization identity/credential workflow outside scope |
| Test fixture leakage | synthetic evidence appears official | synthetic snapshots cannot establish affirmative source/Citator state | real source acceptance pending |

## Security assertions exercised

- different document key or source adapter is denied;
- same source ID on a different host is denied;
- complete vs incomplete rendition changes state as intended;
- content hash changes stale a bound draft;
- a change never rewrites the old draft as current;
- the freshness module contains no network client or scheduler;
- a `VALID_CURRENT` Citator result requires a current freshness watch in
  addition to the pre-existing authority/temporal/span gates.

No feature in this release may file, send, sign, pay, access an account,
contact a court/police authority, alter evidence, or take another external
consequential action.
