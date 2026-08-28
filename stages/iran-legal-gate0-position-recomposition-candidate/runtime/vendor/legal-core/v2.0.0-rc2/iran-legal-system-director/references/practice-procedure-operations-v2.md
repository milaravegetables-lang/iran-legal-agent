# Practice and procedure operations

`OWNER: COMP-PRACTICE-OPERATIONS` · `VERSION: 2.0.0-rc2`

Use this contract for the 14 registered operational workflows: hearing/oral-argument preparation; witness-statement review; formal notice/demand; evidence preservation/legal hold; chronology/strategy; legal memorandum/opinion; filing/service/portal tracking; labor/social-security, tax/customs and administrative/regulatory objections; notarial/registration/corporate/IP operations; client intake/conflict/engagement; case-file/calendar/confidentiality; and insolvency/arbitration/cross-border preflight.

## Intake, conflicts and engagement

Create a `client-intake` record before substantive work. Resolve party identities, aliases, affiliates, adverse parties and existing matters through a `conflict-check`. A check is not complete merely because no match was found; record scope, sources, reviewer and unresolved aliases. Conflict Pending/Positive blocks engagement. Record scope, exclusions, responsible Human professional, fees/authority status, consent and termination conditions in `engagement`; the Skill does not create a lawyer-client relationship or accept representation.

## Docket, filing, service and portals

Keep each material event in `docket-event` and each contemplated filing/submission in `filing-event`. Separate service date, receipt date, decision date and calculated deadline. Preserve the complete current portal screen, visible URL/domain, timestamp, document version/hash, submission receipt and any error. Never infer success from a button click, filename or partial screenshot. Credentials, CAPTCHA, identity verification, payment, signature, transmission, filing, service, registry query and external communication are Human/Live actions; do not perform or claim them without explicit authorization and direct evidence.

## Hearing, witnesses, evidence and work product

Hearing preparation may organize verified issues, authorities, exhibits, time allocations, questions and fallback positions, but must preserve uncertainty and opposing arguments. Witness review may test chronology, first-hand basis, consistency and document anchors; it must never coach, coordinate or manufacture testimony. Legal holds preserve originals, metadata, hashes and custodians and never authorize deletion, concealment, alteration or unlawful access. Strategy and memoranda distinguish facts, assumptions, issues, governing authority, counter-authority, options, risks and decision owner; neither is labelled final legal opinion without current authority and authorized Human review.

## Domain and cross-border operations

For labor/social security, tax/customs and administrative objections, verify the exact decision, issuer, service trace, current forum, standing, deadline, prerequisite and calculation/rate source. For notarial/registration/corporate/IP work, verify identity, authority, title/registry state, formality, consent and current channel. Insolvency, arbitration and cross-border work is specialist-dependent: verify insolvency state/stay, arbitration agreement/scope, seat/rules, governing law, treaty/reciprocity/foreign-law proof and recognition/enforcement route. Unverified current rules or specialist ownership require professional handoff.

## Completion boundary

An operational output is complete only when its workflow completion contract is satisfied and all unresolved items remain visible. Draft eligibility is not signing, filing, service, payment, attendance or legal representation. Human review and Live procedural verification are independent and remain Pending until directly evidenced. One bounded recovery is permitted; repeat failure stops with an incident/handoff, never an automatic loop.
