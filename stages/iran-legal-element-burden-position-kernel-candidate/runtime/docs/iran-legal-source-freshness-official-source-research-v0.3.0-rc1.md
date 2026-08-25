# Official-source research and adapter-qualification plan — v0.3.0-rc1

Research date: 2026-08-21.  This is an implementation planning record, not an
assertion that any adapter is currently enabled or that a listed portal alone
settles a legal question.

## Sources examined

| Source | Official role observed | Engineering use | Runtime status |
|---|---|---|---|
| [qavanin.ir](https://qavanin.ir/) | The public pages expose tenqih/consolidated text, related materials, status-oriented views, and temporal controls. | Candidate for text/status discovery and document/version relation extraction. | `Pending`; no live access qualification in this release. |
| [سامانه ملی قوانین و مقررات / dotic.ir](https://dotic.ir/) | The site identifies the national laws-and-regulations system and exposes law/regulation/judicial-opinion news and institutional categories. | Candidate for regulatory discovery and institution/category change signals. | `Pending`; no live access qualification in this release. |
| [روزنامه رسمی / rrk.ir](https://rrk.ir/) | Official Gazette files are publicly indexed under the official domain. | Candidate for issue-level publication renditions and publication metadata. | `Pending`; no live access qualification in this release. |
| [سامانه ملی آراء / ara.jri.ac.ir](https://ara.jri.ac.ir/) | The Judiciary Research Institute describes a judicial decisions database with court/authority, date, number, group, and research/documentation views. | Candidate for judicial decision identity, dates, issuing body, and relationship research. | `Pending`; no live access qualification in this release. |
| [مرکز پژوهش‌های مجلس](https://rc.majlis.ir/fa/content/law_cd) | The center describes a laws/regulations system and legislative research material. | Candidate for legislative/research corroboration and discovery. | `Pending`; not a substitute for issue/publication/effect proof. |

The protected source registry remains the authority for source-family IDs.  The
table above does not alter that registry, enable a host, or add permissions.

## Why multiple sources are required

A current law answer can depend on several distinct facts: final text,
publication, effective date, amendments/repeal, temporal application to the
event, hierarchy, jurisdiction, and the scope/binding effect of judicial or
administrative material.  A single page can be incomplete, corrected,
superseded, inaccessible, or only navigational.  The runtime therefore needs
separate corroboration paths and a conflict/incompleteness state rather than a
"latest page wins" rule.

## Mandatory per-adapter qualification packet

No adapter can leave `Pending` until all of the following are retained as
reviewable evidence for that exact source family:

1. **Institutional identity** — legal owner/issuer, official HTTPS hostname,
   title/footer/issuer evidence, and source-family mapping.
2. **Access contract** — public/authenticated/paid terms, robots/rate limits,
   user-agent restrictions, captcha/session behavior, and legally permitted
   retrieval route.  Public navigation is not automatic-access permission.
3. **Document identity** — stable identifier, canonical locator, title,
   issuer, adoption/publication/date fields, source type, and duplicate-title
   rules.
4. **Rendition** — exact extraction/rendering plan for HTML/PDF/images,
   pages, footnotes, tables, annexes, amendments, attachments, and OCR gaps.
5. **Version/history** — current vs historical selection, date filter
   semantics, version relation, partial amendments, repeal/suspension/annulment
   detection, corrigenda, and transitional provisions.
6. **Error semantics** — outage/auth/rate-limit/captcha/not-found/empty-query
   behavior.  Every such result must be `unknown` rather than a negative legal
   inference.
7. **Security** — source-ID/host binding, redirect policy, SSRF/DNS controls,
   content-size limits, parser isolation, prompt-injection scanning, and
   private-data handling.
8. **Tests** — positive fixture, stale text, same-title/different issuer,
   cross-host redirect, missing table/annex/footnote, Persian/Arabic character
   normalization, Jalali/Gregorian dates, history selection, partial change,
   duplicate record, outage/rate-limit, and malformed source responses.
9. **Human sign-off** — source owner and Iranian-law reviewer attest only to
   the adapter scope actually tested; this is not a blanket claim about all
   law on the source.

## Source watch plan

The external scheduler to be designed after qualification uses these jobs, each
one-shot and bounded:

| Job | Trigger | Output | Never does |
|---|---|---|---|
| Publication signal check | daily for P0 or adapter-specific official feed/issue index signal | candidate locator list, not legal conclusions | scrape unrestricted pages or infer legal effect |
| Document rendition fetch | selected stable document key | immutable snapshot + full manifest | overwrite a previous snapshot |
| Comparison | candidate snapshot against the watched active hash | `NO_CONTENT_CHANGE` or `CONTENT_HASH_CHANGED` | classify amendment/repeal solely from diff |
| Impact map | detected change | stale IDs and revalidation queue | silently regenerate drafts |
| Legal review | change candidate | verified relation/effect facts or blocker | turn local review record into production acceptance |

For each P0 source, scheduling is both periodic (at most the published
freshness window) and use-triggered (before a consequential current-law
answer).  If a qualified external scheduler misses a run, the system must
report `DUE_FOR_CHECK`, never stretch the window.

## Acceptance gate before live source activation

An adapter can be considered for a separate live-acceptance run only when all
items below are complete for the exact source ID:

- [ ] identity and source owner verified;
- [ ] hostname/redirect/TLS/DNS/SSRF controls tested;
- [ ] retrieval route allowed and rate policy configured;
- [ ] current and historical document semantics tested;
- [ ] full rendition manifest produced for representative HTML/PDF/image cases;
- [ ] publication/effective-date fields mapped without inference;
- [ ] amendment/repeal/annulment/corrigendum/transition ambiguity handled;
- [ ] negative-result/outage behavior fails closed;
- [ ] mutation/adversarial tests pass;
- [ ] privacy, retention, audit, and incident-owner controls accepted;
- [ ] designated Iranian-law reviewer signs the actual adapter scope;
- [ ] separate live acceptance evidence is retained.

Until then, `PENDING_ADAPTER_QUALIFICATION` is the correct answer.
