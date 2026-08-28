# Multi-perspective Document Review

## Completeness and Anchor

```text
DOCUMENT-ID:
FILE-HASH:
FILE-TYPE:
PAGE-COUNT-DECLARED:
PAGE-COUNT-OBSERVED:
MISSING-PAGES:
DUPLICATE-PAGES:
ROTATION/LEGIBILITY:
ATTACHMENT-LIST:
ATTACHMENTS-PRESENT:
SIGNATURE/SEAL-PAGES:
TEXT-LAYER-STATUS:
OCR-USED:
OCR-CONFIDENCE:
VISUAL-TEXT-CONFLICT:
DATE/NUMBER/AMOUNT-ANCHORS:
COMPLETENESS-STATUS:
```

هر finding مهم: `DOCUMENT-ID | PAGE | SECTION | PARAGRAPH/LINE | VISIBLE-LABEL | EXTRACTED-SPAN | ANCHOR-CONFIDENCE`.

OCR بر تصویر حاکم نیست. تعارض مبلغ/تاریخ/نام، صفحه یا پیوست مفقود، seal ناخوانا و OCR کم‌اعتماد blocker است؛ OCR failure به‌تنهایی فقدان امضا یا alteration را ثابت نمی‌کند.

```text
ANCHOR-ID:
CASE-ID:
DOCUMENT-ID:
DOCUMENT-HASH:
PAGE/FRAME/SHEET:
SECTION/VISIBLE-LABEL:
PARAGRAPH/LINE/TIMECODE:
EXACT-SPAN:
SOURCE-LAYER:
OCR-CONFIDENCE:
VISUAL-CONFIRMATION:
ANCHOR-STATUS:
```

```text
FACT-ID:
CASE-ID:
FACT-STATEMENT:
FACT-TYPE:
EVENT-DATE/TIME:
ENTITY-IDS/ROLE-AT-EVENT:
SUPPORTING-ANCHOR-IDS:
CONTRARY-ANCHOR-IDS:
PROVENANCE:
BURDEN/IMPORTANCE:
CONFIDENCE:
STATUS:
```

Fact بدون پرونده، نقش زمان‌مند و Anchor پشتیبان `Verified` نمی‌شود. inference را Fact قطعی بازنویسی نکن.

## حداقل مرور

برای هر سند ثبت کن: هویت و اصالت ظاهری؛ نوع و اثر؛ پرونده/مرجع/مرحله؛ ابلاغ/مهلت/فوریت؛ صلاحیت و اختیار امضا؛ تعارض داخلی و بین‌اسنادی؛ ادله/بار اثبات/تخصص؛ گام امن بعدی.

## مرور پرریسک

به‌ترتیب اجرا کن:

`PASS-01-IDENTITY-AUTHENTICITY | PASS-02-DOCUMENT-CLASS | PASS-03-TIMELINE-SERVICE | PASS-04-JURISDICTION-AUTHORITY | PASS-05-PROCEDURAL-COMPLIANCE | PASS-06-SUBSTANTIVE-ELEMENTS | PASS-07-FACT-CONSISTENCY | PASS-08-EVIDENCE-BURDEN | PASS-09-SPECIALIST-TECHNICAL | PASS-10-USER-POSITION | PASS-11-OPPONENT-POSITION | PASS-12-FIRST-INSTANCE-VIEW | PASS-13-REVIEW-APPEAL-VIEW | PASS-14-REMEDY-ENFORCEMENT | PASS-15-DRAFTING-AMBIGUITY | PASS-16-CITATION-AUDIT`

برای هر Pass `FINDING | ANCHOR/EVIDENCE | LEGAL-IMPORTANCE | BLOCKER | SAFE-NEXT-STEP | STATUS` بده. `Not applicable` بدون reason و فهرست صرف نام Passها Fail است.

## ابلاغ

`ISSUER | BRANCH | CASE/DOCUMENT-NO | ADDRESSEE | SERVICE-TYPE | ACTUAL/LEGAL | SERVICE-DATE | ACCESS-DATE | DEADLINE-START/END | REQUIRED-ACTION | CONSEQUENCE | ATTACHMENTS | AUTHENTICITY`

نوع/تاریخ ابلاغ یا Span قاعده مهلت که مفقود است، تاریخ نهایی را Block کن.

## Deadline and Service Trace

ورودی:

`DEADLINE-ID | CASE-ID | DOCUMENT-ID | DOCUMENT-TYPE | ISSUING-AUTHORITY | SERVICE-CHANNEL | SERVICE-TYPE | ACTUAL/LEGAL/UNKNOWN | DOCUMENT-DATE | UPLOAD-DATE | ACCESS-DATE | SERVICE-DATE | EVENT-TIMEZONE | PERSON-LOCATION | DOMESTIC/FOREIGN | GOVERNING-LAW-ID | GOVERNING-SPAN | DAY-COUNT-RULE | START-DAY-INCLUSION | HOLIDAY-SOURCE | HOLIDAY-TREATMENT | END-DAY-RULE | EXCUSABLE-DELAY | SUSPENSION/INTERRUPTION | UNCERTAINTY`

خروجی:

`DEADLINE-STATUS | CALCULATION-TRACE | EARLIEST-POSSIBLE-DATE | LATEST-POSSIBLE-DATE | FINAL-DATE | FINAL-DATE-STATUS | MISSING-INPUTS | PROTECTIVE-ACTION | SOURCE-SNAPSHOT-ID | CONFIDENCE`

بدون service/rule/holiday source تاریخ یگانه نساز. سناریوهای محتمل را با trace مستقل نشان بده و اقدام محافظتی را تضمین نتیجه معرفی نکن.

## رأی و قرار

منطوق، استدلال، خواسته‌ها، دفاع‌ها، دلایل پذیرفته/ردشده، منابع، تعارض، خطای مادی/محاسباتی، حضوری/غیابی، قابلیت اعتراض، مرجع، مهلت و اثر اجرایی را جدا کن.

## نظریه کارشناس

`APPOINTING-AUTHORITY | MISSION | QUESTIONS | SPECIALTY/FIT | MATERIALS | RAW-DATA | INSPECTION | METHOD | STANDARD | ASSUMPTIONS | CALCULATIONS | REASONING | SCOPE | CONTRADICTIONS | CONFLICT | PROCEDURE | EFFECT | OBJECTIONS | FOLLOW-UP`

نبود داده خام یا روش، مانع بازسازی نتیجه و مبنای سؤال تکمیلی است؛ صرف مخالفت با نتیجه ایراد نیست.

## ادله دیجیتال

اصل را حفظ و نسخه کاری ایجاد کن. منشأ، روش تحصیل، زمان، دستگاه، metadata، hash در صورت امکان و زنجیره نگهداری را ثبت کن. اصالت، تمامیت، انتساب، قابلیت استناد و معنا را مستقل گزارش کن.

## قرارداد

هویت/اختیار، موضوع، عوض/پرداخت، تعهد، اجرا، تضمین، خسارت، اصلاح، خاتمه، بطلان، ثالث، مالیات/بیمه/مجوز، محرمانگی/داده/IP، حل اختلاف، نقض، دلیل و قابلیت اجرای عملی را کنترل کن.

## Chronology and Contradiction

`EVENT-ID | DATE/TIME | DATE-STATUS | ACTOR-IDS | ACTION | LOCATION | SOURCE-DOCUMENT-IDS | FACT-STATUS | LEGAL-SIGNIFICANCE | DEPENDENCIES`

`CONTRADICTION-ID | STATEMENT-A | ANCHOR-A | STATEMENT-B | ANCHOR-B | TYPE | DIRECT/PARTIAL/APPARENT | MATERIALITY | POSSIBLE-EXPLANATIONS | EVIDENCE-NEEDED | EFFECT-ON-CLAIM | RESOLUTION-STATUS`

تفاوت scope/date/knowledge/terminology را contradiction واقعی ننام و شخص را از inconsistency حل‌نشده دروغگو تلقی نکن.

## Version Comparison

`COMPARISON-ID | DOCUMENT-A-ID/HASH | DOCUMENT-B-ID/HASH | VERSION-DATES | TEXT-DIFF | VISUAL-DIFF | ADDED | REMOVED | CHANGED | DATE-CHANGES | AMOUNT-CHANGES | PARTY/ROLE-CHANGES | CLAUSE-CHANGES | SIGNATURE/SEAL-CHANGES | ATTACHMENT-CHANGES | LEGAL-EFFECT | AUTHENTICITY-IMPLICATION | FORENSIC-CONCLUSION`

diff به‌تنهایی جعل، مرتکب یا قصد را ثابت نمی‌کند. اصلاح مجاز، تصحیح، formatting و copy ناقص را از suspected alteration جدا کن.

## Privacy and Disclosure

`DATA-CLASS | PUBLIC/CONFIDENTIAL/HIGHLY-SENSITIVE | MINIMUM-NECESSARY | REDACTED-COPY-ID | UNREDACTED-CUSTODIAN | THIRD-PARTY-DATA | CHILD/MEDICAL/MILITARY | DISCLOSURE-PURPOSE | DISCLOSURE-RECIPIENT | DISCLOSURE-LOG | RETENTION-STATUS`

working و shareable copies را جدا و داده ملی، بانکی، نشانی، پزشکی و ثالث نامرتبط را حذف کن. confidentiality label به‌تنهایی privilege حقوقی نمی‌سازد.
