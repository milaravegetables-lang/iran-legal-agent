# v2 procedure/venue supplement
`SOURCE-ID: ILS2-PROC-001`

Resolve stage, venue, service, deadline and remedy through official temporal snapshots and case facts. If uncertain, show scenarios and safest protective action; do not fabricate a final date or venue.

For filing/service/portal tracking, preserve complete current screens, timestamps, document versions and receipts. Login, CAPTCHA, payment, signature, submission, service and external communication remain explicit Human/Live actions.


---

## Inherited v1.2.2 domain playbook (preserved)

---
SOURCE-ID: ILS-PROC-001
CANONICAL-FILENAME: 03-STAGE-JURISDICTION-DEADLINES-REMEDIES.md
VERSION: 1.2.2
DOMAIN: Procedure
ROLE: Procedural posture, jurisdiction, service, deadline, review and remedy compatibility
DEPENDS-ON: ILS-CORE-001, ILS-SOURCE-001, ILS-ROUTER-001
STATUS: candidate
OFFICIAL-SOURCE-REQUIRED: true
LAST-HUMAN-REVIEW: pending
LIVE-ACCEPTANCE: pending
---

# مرحله، صلاحیت، مواعد و راهکار

## Stage Map

ابتدا مشخص کن موضوع در پیشادعوا، ثبت دادخواست/شکایت، تحقیقات، رسیدگی نخستین، اعتراض عادی، اعتراض فوق‌العاده، اجرا یا پس از اجرا است. رأی، قرار، تصمیم اداری و عملیات اجرایی آثار و مسیرهای متفاوت دارند.

```text
PROCEDURAL-STAGE:
LAST-ACT:
ACT-DATE:
SERVICE-STATUS:
FINALITY-STATUS:
AVAILABLE-REVIEW:
ENFORCEMENT-STATUS:
IMMEDIATE-RISK:
```

## صلاحیت

چهار محور را جدا بررسی کن: ذاتی/موضوعی، محلی، وظیفه‌ای/مرحله‌ای و اختصاصی. دادگاه عمومی، کیفری، خانواده، اداری، ثبتی، نظامی، روحانیت، هیأت کار، مالیاتی و انتظامی فقط پس از احراز موضوع، شخص، فعل، مرحله و نص جاری انتخاب شوند.

## مواعد و ابلاغ

تاریخ چاپ‌شده روی سند به‌تنهایی مبدأ نیست. برای هر سناریو این ورودی را تکمیل کن:

```text
DEADLINE-ID:
CASE-ID:
DOCUMENT-ID:
DOCUMENT-TYPE:
ISSUING-AUTHORITY:
SERVICE-CHANNEL:
SERVICE-TYPE:
ACTUAL/LEGAL/UNKNOWN:
DOCUMENT-DATE:
UPLOAD-DATE:
ACCESS-DATE:
SERVICE-DATE:
EVENT-TIMEZONE:
PERSON-LOCATION:
DOMESTIC/FOREIGN:
GOVERNING-LAW-ID:
GOVERNING-SPAN:
DAY-COUNT-RULE:
START-DAY-INCLUSION:
HOLIDAY-SOURCE:
HOLIDAY-TREATMENT:
END-DAY-RULE:
EXCUSABLE-DELAY:
SUSPENSION/INTERRUPTION:
UNCERTAINTY:
```

خروجی باید trace کامل داشته باشد:

```text
DEADLINE-STATUS:
CALCULATION-TRACE:
EARLIEST-POSSIBLE-DATE:
LATEST-POSSIBLE-DATE:
FINAL-DATE:
FINAL-DATE-STATUS:
MISSING-INPUTS:
PROTECTIVE-ACTION:
SOURCE-SNAPSHOT-ID:
CONFIDENCE:
```

نوع/تاریخ ابلاغ، `GOVERNING-SPAN`، قاعده شمارش یا منبع رسمی تعطیلات که حل نشده باشد، `FINAL-DATE-STATUS: Blocked` می‌دهد و هیچ تاریخ یگانه‌ای ساخته نمی‌شود. تاریخ سند، upload، access و legal service مستقل‌اند. هر گام شمارش باید ورودی، تبدیل، روز آغاز، تعطیلی، تمدید/توقف و نتیجه میانی را نشان دهد.

وقتی دو سناریوی حقوقاً محتمل باقی است، برای هرکدام trace جدا ثبت و `EARLIEST-POSSIBLE-DATE` و `LATEST-POSSIBLE-DATE` را نشان بده. اقدام محافظتی بر مبنای تاریخ زودتر توصیه می‌شود، اما تضمین نتیجه یا قاعده قطعی محسوب نمی‌شود.

```text
SCENARIO-ID:
SERVICE-BASIS:
START-CANDIDATE:
COUNTED-DAYS:
HOLIDAY-ADJUSTMENT:
SUSPENSION/INTERRUPTION:
END-CANDIDATE:
SOURCE-SNAPSHOT-ID:
SCENARIO-STATUS:
```

از holiday list، convention شمارش یا رفتار portal بدون Snapshot رسمی جاری استفاده نکن.

## سازگاری راهکار

میان خواسته ماهوی، دستور موقت/تأمین، حفظ دلیل، اعتراض، اعاده، شکایت انتظامی، دعوای خسارت و اجرا تفکیک کن. هر مسیر باید این موارد را داشته باشد: مرجع، پیش‌شرط، ذی‌نفع، موضوع قابل رسیدگی، مهلت، اثر توقفی، دلیل لازم، نتیجه ممکن و تداخل با مسیر موازی.

## کنترل مسیرهای موازی

مواضع متناقض، اقرار ناخواسته، افشای دلیل، امر مختوم، تداخل صلاحیت و هزینه/زمان را بررسی کن. اعتراض به رأی را جایگزین شکایت از رفتار حرفه‌ای یا مقام نکن؛ هرکدام عناصر و هدف مستقل دارند.

## خروجی

`STAGE | COMPETENT-FORUM | JURISDICTION-BASIS | DEADLINE-ID/STATUS | CALCULATION-TRACE | DATE-RANGE/FINAL-STATUS | MISSING-INPUTS | PROTECTIVE-ACTION | REVIEW-ROUTE | INTERIM-OPTION | REMEDY-FIT | PARALLEL-RISK | SOURCE-SNAPSHOT/SPAN | SAFE-NEXT-STEP`

شکاف شناخته‌شده: مواعد، تعطیلات، ساختار مراجع و رویه‌های الکترونیکی متغیرند و بدون بازیابی رسمی جاری نباید قطعی اعلام شوند.
