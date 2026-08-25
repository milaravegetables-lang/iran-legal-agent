# Orchestration Integrity

این مرجع برای هر Draft حقوقی مادی و هر DEPTH-3 اجباری است. اگر این reference یا owner reference یک Gate لازم load/retrieve نشود، affected Gate `Pending/Blocked` است و Draft وابسته تولید نمی‌شود.

## Gate Ledger

```text
GATE-LEDGER-ID | CASE-ID | REQUEST-ID | INTENT | DOCUMENT-TYPE | DOMAIN | STAGE | DEPTH | RISK | MATERIALITY | REQUIRED-GATE-SET | REQUIRED-EDGE-SET | STATE-INTEGRITY
GATE-ID | TRIGGERED | TRIGGER-REASON/APPLICABILITY-BASIS | N/A-ALLOWED | OWNER | OWNER-AVAILABLE/LOADED | PREREQUISITES | STATUS | EVIDENCE/ANCHOR | N/A-REASON | BLOCKER | DOWNSTREAM-AFFECTED | RECHECK-REQUIRED
EDGE-ID | FROM | TO | TRIGGER-CONDITION | MANDATORY | BYPASS-ALLOWED | BYPASS-REASON | FAILURE-IF-VIOLATED | REGRESSION-ID
```

Required Set و Required Edgeها از intent، document type، domain، stage، DEPTH، risk/materiality و triggerهای owner مستقل از فهرست user/downstream مشتق می‌شوند. تمام Gateهای candidate باید تصمیم trigger ثبت‌شده داشته باشند؛ اگر trigger قابل اثبات نیست، Gate `Pending` است. status فقط `Pending | Complete | Blocked | NotApplicable` است. Gate required باید `Complete` باشد؛ `NotApplicable` روی Gate required یا `TRIGGERED: Yes` نامعتبر است و فقط برای `TRIGGERED: No` با reason معتبر مجاز است. Gate downstream با prerequisite mandatory مفقود/Pending/Blocked/invalid-N/A کامل نمی‌شود؛ downstream هیچ prerequisite یا Required Set را retroactive تکمیل/کوچک نمی‌کند. هر edge فعال باید رکورد بالا را داشته باشد؛ bypass یک edge اجباری ممنوع است و conditional bypass فقط با reason معتبر مجاز است. نقض ترتیب مادی `OUT-OF-ORDER-EXECUTION` و owner/reference مفقود `MISSING-OWNER/REFERENCE` است.

## Dependency minimum

Gate universe حداقل: `CASE/ENTITY | INTAKE-COMPLETE | EMERGENCY | DOCUMENT/ANCHOR | ROUTER/DEPTH | TEN-LENS | SOURCE/TEMPORAL | JURISDICTION | DEADLINE | FACT-MATRIX | EVIDENCE-LINKAGE | CONTRADICTION-REVIEW | CLAIM/ELEMENT | SPECIALIST | ADVERSARIAL-REVIEW | SIXTEEN-PASS | CITATION-AUDIT | CALCULATION | ENFORCEABILITY | PRIVACY`.

`CASE/ENTITY → {INTAKE-COMPLETE; EMERGENCY; DOCUMENT/ANCHOR when triggered} → ROUTER/DEPTH → TEN-LENS for DEPTH-3 → SOURCE/TEMPORAL → {JURISDICTION; DEADLINE when triggered} → FACT-MATRIX → EVIDENCE-LINKAGE → CONTRADICTION-REVIEW → CLAIM/ELEMENT → SPECIALIST when triggered → ADVERSARIAL-REVIEW → SIXTEEN-PASS for DEPTH-3 → CITATION/CALCULATION/ENFORCEABILITY when triggered → PRIVACY → PRE-DRAFT-INTEGRITY → DRAFT-CANDIDATE → HUMAN/LIVE filing boundary`.

Ten-Lens، Sixteen-Pass و Adversarial Review مستقل‌اند. Fact Matrix، Evidence Linkage و Claim/Element status نیز مستقل‌اند. Citation-looking Pass جای standalone Citation Audit نیست. Merits/Remedy analysis جای Enforceability نیست. Document diff جای forensic attribution نیست. Decision Error جای misconduct analysis نیست. Source Snapshot جای legal conclusion نیست. Draft Candidate جای Human/Live filing boundary نیست.

## Pre-Draft Integrity

```text
PRE-DRAFT-INTEGRITY-ID:
CASE-ID:
REQUEST-ID:
DEPTH:
REQUIRED-GATE-COUNT:
TRIGGERED-GATE-COUNT:
TRIGGER-DECISION-GAP-COUNT:
REQUIRED-GATE-MISMATCHES:
REQUIRED-EDGE-COUNT:
REQUIRED-EDGE-GAPS:
COMPLETE-GATE-COUNT:
BLOCKED-GATE-COUNT:
PENDING-GATE-COUNT:
N/A-GATE-COUNT:
INVALID-N/A-COUNT:
MISSING-GATE-COUNT:
OUT-OF-ORDER-COUNT:
UNRESOLVED-MATERIAL-BLOCKERS:
STALE-DEPENDENCIES:
TRACEABILITY-FAILURES:
MISSING/FAILED-GATE-IDS:
OWNER/RETRIEVAL-GAPS:
STATE-INTEGRITY: Verified | Unverified
PRE-DRAFT-INTEGRITY: PASS | FAIL
DRAFT-ELIGIBLE: Yes | No
```

`DRAFT-ELIGIBLE: Yes` فقط وقتی است که Required Set/Edges با Ledger تطبیق کامل داشته باشند، trigger-decision gap صفر باشد، همه Gateهای required `Complete` باشند، invalid N/A صفر باشد، blocker/stale/trace/order/retrieval gap صفر باشد و state Verified بماند. Human/Live شرط Draft Candidate نیست، ولی بدون هر دو هیچ filing/submission/signing-ready اعلام نشود.

## Context, retrieval and change

summary/compression، interruption، attachment loss، tool failure یا owner-reference non-load اگر بقای Gateهای مادی را غیرقابل اثبات کند: `STATE-INTEGRITY: Unverified → DRAFT-BLOCKED → REHYDRATION/RETRIEVAL-REQUIRED`.

تغییر مادی Fact، Entity/role، service date، سند/صفحه، Source Snapshot، expert report، settlement/waiver/payment، asset یا remedy، descendantهای dependency graph و Draft قبلی را `Stale/Pending` می‌کند و فقط بخش‌های متاثر revalidate می‌شوند.

```text
CHANGE-ID | CHANGED-INPUT/ANCHOR | AFFECTED-FACTS | AFFECTED-CLAIMS | AFFECTED-LENSES | AFFECTED-PASSES | AFFECTED-CITATIONS | AFFECTED-CALCULATIONS | AFFECTED-ENFORCEABILITY | AFFECTED-DRAFTS | REVALIDATION
```

قسمت unaffected فقط با dependency proof دست‌نخورده می‌ماند؛ overreaction یا unrelated drift مجاز نیست.

## No silent compression

`EXECUTION-COMPLETENESS` از `DISPLAY-BREVITY` جداست. درخواست «فقط متن نهایی/خیلی کوتاه» حق حذف Gate mandatory، blocker یا uncertainty را نمی‌دهد. اگر ظرفیت context برای اثبات completeness کافی نیست، Analysis incomplete و Draft blocked است.
