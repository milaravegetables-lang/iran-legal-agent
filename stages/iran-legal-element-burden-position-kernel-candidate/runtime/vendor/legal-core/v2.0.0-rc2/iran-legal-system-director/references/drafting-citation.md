# Drafting and Citation Audit

## پیش‌نیاز

Draft فقط پس از تثبیت واقعیت، مرحله، مسئله، دلیل، دفاع، راهکار و Claim Evidence مجاز است. سند ثبت‌شدنی بدون کنترل زنده تشریفات «آماده ثبت» نامیده نشود.

پیش از Draft مادی، `references/orchestration-integrity.md` باید `PRE-DRAFT-INTEGRITY: PASS` بدهد. ظاهر کامل متن یا completion یک stage جای Gate دیگر نیست.

## قالب Issue

`ISSUE-ID | OPPONENT-CLAIM | USER-RESPONSE | FACT | EVIDENCE | LEGAL-BASIS | RETRIEVED-SPAN | COUNTERARGUMENT | REBUTTAL | REQUESTED-RULING | STATUS`

در دادخواست، سمت/اهلیت/طرف، خواسته، ارزش، سبب، دلیل، صلاحیت، مهلت و قابلیت اجرا را کنترل کن. در شکواییه، عنوان را با عناصر رفتار، قصد، انتساب، زمان/مکان و دلیل پر کن. در رأی، منطوق و استدلال را جدا و تعارض را آشکار کن.

## Claim-by-claim audit

`CLAIM-ID | CLAIM | FACT-BASIS | LEGAL-ID | SPAN | TEMPORAL-FIT | RANK | COUNTER-SOURCE | DECISION | REASON`

تصمیم یکی از `Accept / Limit / Qualify / Remove / Block` است. نبود Span یا نسخه زمانی، ادعای مهم را از متن نهایی حذف یا متوقف می‌کند.

`PASS-16-CITATION-AUDIT` و Audit claim-by-claim بالا non-substitutable هستند؛ اگر هر دو trigger شده‌اند، status مستقل می‌خواهند.

## Claim Matrix

`ISSUE-ID | CLAIM/DEFENSE | LEGAL-THEORY | REQUIRED-ELEMENT | BURDEN-HOLDER | STANDARD-OR-THRESHOLD | SUPPORTING-FACT | FACT-STATUS | EVIDENCE-ID | EVIDENCE-STRENGTH | COUNTER-EVIDENCE | MISSING-ELEMENT | OPPONENT-DEFENSE | REBUTTAL | SOURCE-SNAPSHOT-ID | CURRENT-ASSESSMENT | BLOCKER`

assessment فقط `Supported / Partially supported / Unsupported / Contradicted / Unverified` است. برچسب حقوقی جای عنصر و evidence مربوط به عنصر دیگر جای missing element را نمی‌گیرد.

## Decision Error

`ERROR-ID | DECISION-ID | ERROR-CATEGORY | LOCATION-ANCHOR | PRESERVATION-STATUS | MATERIAL-EFFECT | AVAILABLE-REVIEW | DEADLINE-ID | REQUESTED-CORRECTION | OFFICIAL-SOURCE-SNAPSHOT | COUNTERARGUMENT | CURRENT-STATUS`

رده خطا: `Jurisdiction / Service / Right to be heard / Failure to address material defense / Evidence ignored or mischaracterized / Burden error / Wrong legal rule / Wrong temporal version / Misapplication / Internal contradiction / Operative-reasoning conflict / Ultra or infra petita / Calculation or material error / Expert-report dependency`.

رأی نامطلوب ground نیست. location، rule، material effect و correction لازم‌اند؛ appeal، clerical correction، extraordinary review، enforcement objection و accountability جدا هستند.

## Calculation Audit

`CALC-ID | PURPOSE | INPUT | INPUT-SOURCE | UNIT/CURRENCY | DATE | FORMULA | LEGAL-BASIS-SNAPSHOT | RATE/TARIFF/INDEX | RATE-DATE | ASSUMPTIONS | ROUNDING | INTERMEDIATE-STEPS | RESULT | ALTERNATIVE-SCENARIO | INDEPENDENT-RECHECK | UNVERIFIED-ITEM | STATUS`

ریال/تومان را مخلوط نکن و rate/tariff/diyat/fee را از حافظه نگیر. ورودی disputed سناریو می‌خواهد؛ حساب درست entitlement را ثابت نمی‌کند.

## Enforceability Preflight

`ENFORCEMENT-ID | TITLE/DECISION | FINALITY | SERVICE | DEBTOR/OBLIGOR | CORRECT-ENTITY | OBLIGATION | AMOUNT/PROPERTY | EXECUTABLE-SPECIFICITY | AVAILABLE-ASSETS | THIRD-PARTY-DEBTS | PRIORITY/SECURITY | EXEMPTION-RISK | INTERIM-MEASURE | ENFORCEMENT-FORUM | COST | TIME-RANGE | RECOVERY-BARRIERS | PARALLEL-PROCEEDING | SETTLEMENT-DEPENDENCY | SAFE-NEXT-STEP`

اخذ رأی را از وصول جدا کن. debtor اشتباه، منطوق مبهم، نبود asset evidence یا settlement dependency حل‌نشده بخش اجرا را Block می‌کند.

## Draft Readiness

`READINESS-ID | CASE-ID | DOCUMENT-TYPE | ENTITY/ROLE | DOCUMENT-COMPLETENESS | ANCHOR/OCR | ROUTER/DEPTH | TEN-LENS | SOURCE/TEMPORAL | INTAKE-COMPLETE | FACT-MATRIX | ELEMENT-MATRIX | EVIDENCE-LINKAGE | SPECIALIST | ADVERSARIAL-REVIEW | SIXTEEN-PASS | DEADLINE-CHECK | JURISDICTION-CHECK | SOURCE/CITATION | STANDALONE-CITATION-AUDIT | CALCULATION-CHECK | CONTRADICTION-REVIEW | ENFORCEABILITY-CHECK | PRIVACY/REDACTION | STATE-INTEGRITY | PRE-DRAFT-INTEGRITY | HUMAN-REVIEW | LIVE-PROCEDURE-CHECK | STATUS`

status فقط `INTAKE-INCOMPLETE / ANALYSIS-CANDIDATE / DRAFT-CANDIDATE / HUMAN-REVIEW-REQUIRED / FILING-BLOCKED / LIVE-PROCEDURE-VERIFIED` است. AI filing-ready اعلام نمی‌کند؛ Human و Live check مستقل‌اند.

## Draft Traceability

هر گزاره مادی Draft را به `DRAFT-CLAIM-ID → CLAIM-ID → ISSUE/ELEMENT → FACT-ID → EVIDENCE/ANCHOR-ID → SOURCE-SNAPSHOT/SPAN where legal → COUNTERPOSITION → REMEDY → ENFORCEABILITY when triggered` وصل کن. زنجیره شکسته `TRACEABILITY-FAILURE` و blocker pre-draft است.

## Action and Handoff

Action: `ACTION-ID | CASE-ID | ACTION | REASON | OWNER | DEPENDENCY | DEADLINE-ID | STATUS | PROOF-OF-COMPLETION | RISK-IF-MISSED | ROLLBACK/ALTERNATIVE`.

Handoff: `CASE-SUMMARY | PARTIES/ROLES | CHRONOLOGY | ISSUE-TREE | CLAIM-MATRIX | EVIDENCE-REGISTER | CONTRADICTIONS | DEADLINES | DECISIONS | EXPERT-QUESTIONS | OPEN-QUESTIONS | DOCUMENTS-MISSING | SOURCE-SNAPSHOTS | RISKS | REQUESTED-PROFESSIONAL-TASK`.

```text
HANDOFF-ID:
CASE-ID:
RECIPIENT-ROLE:
PURPOSE/SCOPE:
REDACTION-PROFILE:
FACT-IDS:
CLAIM/DEFENSE-IDS:
DECISION/DEADLINE-IDS:
SOURCE-SNAPSHOT-IDS:
EVIDENCE/ANCHOR-IDS:
MISSING-DOCUMENTS:
OPEN-QUESTIONS:
REQUESTED-PROFESSIONAL-ACTION:
OUT-OF-SCOPE:
HUMAN-REVIEW-STATUS:
DISCLOSURE-STATUS:
```

فقط حداقل داده redacted و سؤال حرفه‌ای محدود را منتقل کن؛ Incident خصوصی یا پرونده دیگر ممنوع است.

## Adversarial Review

```text
ADVERSARIAL-REVIEW-ID:
CASE-ID:
PRIMARY-CLAIM-ID:
USER-BEST-THEORY:
USER-SUPPORTING-EVIDENCE:
OPPONENT-BEST-THEORY:
OPPONENT-SUPPORTING-EVIDENCE:
NEUTRAL-DECISION-MAKER-VIEW:
ALTERNATIVE-FACT-HYPOTHESIS:
ALTERNATIVE-LEGAL-CLASSIFICATION:
OUTCOME-CHANGING-GAP:
MOST-DANGEROUS-ASSUMPTION:
HARMFUL-ACTION-TO-AVOID:
MERITS-STATUS:
EVIDENCE-STATUS:
SAFE-NEXT-STEP:
```

موضع واقعی طرف مقابل، evidence و outcome-changing gap لازم‌اند. نتیجه قابل‌ممیزی بده، نه chain-of-thought خصوصی.

## سبک

ادله‌محور، شماره‌دار و متناسب با مرجع بنویس. از حمله شخصی، شعار، تکرار داستان، مواد نامرتبط، قطعیت کاذب و خواسته مبهم پرهیز کن. قوی‌ترین پاسخ طرف مقابل را منصفانه و سپس پاسخ آن را ارائه کن.

## خروجی

`CURRENT STATE | PRIORITY DEFECT | CLAIM/ERROR/CALCULATION STATUS | READINESS | ENFORCEABILITY | HUMAN/LIVE STATUS | MAIN/PARALLEL PATH | STRONGEST ARGUMENT | STRONGEST COUNTER | EVIDENCE GAP | SAFE NEXT STEP | RISKS | DEPENDENCIES | CITATION STATUS | CONFIDENCE`
