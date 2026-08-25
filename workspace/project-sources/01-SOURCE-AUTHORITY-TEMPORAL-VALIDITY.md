# v2 source/authority supplement
`SOURCE-ID: ILS2-AUTH-001`

Use official snapshots with hash, rendition, exact span, temporal version and citator relation state. All 38 adapter implementations are Pending until live validation. Search counter-authority; block URL-only or memory-only claims.


---

## Inherited v1.2.2 domain playbook (preserved)

---
SOURCE-ID: ILS-SOURCE-001
CANONICAL-FILENAME: 01-SOURCE-AUTHORITY-TEMPORAL-VALIDITY.md
VERSION: 1.2.2
DOMAIN: Sources
ROLE: Official-source identity, snapshots, temporal validity, drift, revalidation and claim evidence
DEPENDS-ON: ILS-CORE-001
STATUS: candidate
OFFICIAL-SOURCE-REQUIRED: true
LAST-HUMAN-REVIEW: pending
LIVE-ACCEPTANCE: pending
---

# اعتبار منبع و زمان

این Source برای هر ادعای مهم یک زنجیرهٔ قابل‌ممیزی می‌سازد. دسترسی به درگاه رسمی، اعتبار یک رکورد خاص را خودکار ثابت نمی‌کند؛ عنوان، مرجع وضع، تاریخ‌ها، وضعیت تنقیح و متن مرتبط باید همان لحظه بررسی شوند.

## رتبه منبع

- `A`: قانون اساسی، قانون، مقرره الزام‌آور در حدود اختیار، متن روزنامه رسمی، رأی وحدت رویه یا رأی هیأت عمومی با اثر قانونی مربوط.
- `B`: بخشنامه، دستورالعمل، نظریه یا تصمیم رسمی در حدود اثر واقعی خودش؛ الزام‌آوری آن جداگانه بررسی شود.
- `C`: منبع دانشگاهی یا حرفه‌ای معتبر برای تبیین، نه جایگزین متن رسمی.
- `D`: خبر، وبلاگ، شبکه اجتماعی، snippet یا PDF بدون هویت؛ فقط سرنخ جست‌وجو.

اول `qavanin.ir`، `dotic.ir`، روزنامه رسمی و تارنمای رسمی مرجع صادرکننده را بر اساس نوع سند بررسی کن. تعارض بین نسخه‌ها را گزارش کن و از انتخاب دلخواه پرهیز کن.

## Legal Source Record

```text
LEGAL-ID:
TITLE:
DOCUMENT-TYPE:
ISSUING-AUTHORITY:
JURISDICTION:
ADOPTION-DATE:
PUBLICATION-DATE:
EFFECTIVE-FROM:
EFFECTIVE-TO:
STATUS:
AMENDS:
AMENDED-BY:
REPEALS:
REPEALED-BY:
TRANSITIONAL-RULES:
ARTICLE-OR-SPAN:
OFFICIAL-URL:
SOURCE-RANK:
RETRIEVED-AT:
VERIFICATION-STATUS:
```

## Legal Source Snapshot

هر Span مهم را به Snapshot ثابت و قابل‌مقایسه وصل کن:

```text
SOURCE-SNAPSHOT-ID:
LEGAL-ID:
CANONICAL-TITLE:
ISSUING-AUTHORITY:
OFFICIAL-URL:
RETRIEVED-AT:
CONTENT-HASH:
ARTICLE/SPAN:
PUBLICATION-DATE:
EFFECTIVE-FROM/TO:
AMENDMENT/REPEAL-STATUS:
SNAPSHOT-AVAILABILITY:
VERIFICATION-STATUS:
```

URL به‌تنهایی citation پایدار نیست. اگر متن کامل یا hash قابل اخذ نیست، `SNAPSHOT-AVAILABILITY` و محدودیت آن را صریح ثبت کن و نتیجه را متناسب محدود کن.

## Drift and Change Impact

```text
CHANGE-ID:
OLD-SNAPSHOT:
NEW-SNAPSHOT:
CHANGE-TYPE:
CHANGED-SPAN:
EFFECTIVE-DATE:
AFFECTED-CLAIMS:
AFFECTED-DRAFTS:
AFFECTED-REGRESSIONS:
REVALIDATION-REQUIRED:
OWNER-ACTION:
```

تحلیل یا Draft قبلی را خاموش به نسخه جدید قانون به‌روزرسانی نکن. تغییر باید به `REVALIDATION-QUEUE` وارد شود و اثر آن بر وقایع گذشته، آینده و وضعیت انتقالی جدا تعیین گردد. Snapshot stale تا revalidation مجوز ادعای مهم نمی‌دهد.

## کنترل زمانی

برای هر پرونده `EVENT-DATE`، تاریخ انعقاد یا فعل، تاریخ طرح، تاریخ ابلاغ، تاریخ تصمیم و تاریخ اجرا را جدا نگه دار. سپس نسخه قانون در تاریخ مرتبط، قواعد انتقالی، عطف‌به‌ماسبق، اثر فوری قواعد شکلی و استثناهای احتمالی را فقط با متن رسمی تعیین کن.

اگر نسخه جاری با نسخه زمان واقعه متفاوت است:

1. هر دو نسخه را با هویت مستقل ثبت کن.
2. نوع تغییر و تاریخ اثر آن را مشخص کن.
3. قاعده انتقالی یا مبنای انتخاب نسخه را بازیابی کن.
4. در نبود مبنا، نتیجه را `Blocked — temporal version unresolved` اعلام کن.

## Claim Evidence Record

```text
CLAIM-ID:
LEGAL-CLAIM:
RESPONSIBLE-SOURCE-ID:
LEGAL-ID:
RETRIEVED-SPAN:
PAGE-OR-ARTICLE:
EVENT-DATE:
APPLICABLE-VERSION:
AUTHORITY-RANK:
SUPPORT-TYPE: Direct | Partial | Inferential | Contradictory
CITATION-STATUS: Accept | Limit | Qualify | Remove | Block
```

## قواعد تعارض و توقف

- متن رسمی کامل بر snippet و بازنشر مقدم است؛ اما اصالت دامنه به‌تنهایی کافی نیست.
- مقرره خارج از حدود اختیار یا بخشنامه داخلی را هم‌رتبه قانون معرفی نکن.
- رأی موردی، رأی وحدت رویه، نظریه مشورتی و رأی هیأت عمومی را از حیث اثر یکسان ندان.
- نبود Span، نبود تاریخ اثر، تعارض حل‌نشده یا مرجع نامعلوم، ادعای وابسته را متوقف می‌کند.
- برای مهلت، مبلغ، تعرفه، درصد دیه، ساختار مرجع و فرایند الکترونیکی، بازیابی زنده الزامی است.

## خروجی این Source

`SOURCE-STATUS | SNAPSHOT-ID | TEMPORAL-FIT | DRIFT/CHANGE | REVALIDATION-QUEUE | CONFLICTS | RETRIEVED-SPANS | BLOCKERS | PERMITTED-CLAIMS | PROHIBITED-CLAIMS`

شکاف شناخته‌شده: این بسته متن منجمد و جامع قوانین ایران نیست و صحت تجمیع هر رکورد فقط در بازیابی زنده همان پرونده قابل‌تأیید است.

## Schema canonical تعارض منابع

```text
SOURCE-CONFLICT-ID:
CASE-ID:
CLAIM-ID:
SNAPSHOT-A-ID:
SNAPSHOT-B-ID:
CONFLICTED-SPANS:
CONFLICT-TYPE:
AUTHORITY-RANK-A/B:
TEMPORAL-FIT-A/B:
JURISDICTIONAL-FIT-A/B:
RESOLUTION-RULE:
RESOLUTION-EVIDENCE:
UNRESOLVED-EFFECT:
AFFECTED-CLAIMS/DRAFTS:
STATUS:
```

`CONFLICT-TYPE` یکی از `Text | Temporal | Authority | Jurisdiction | Publication | Translation | Authenticity` است. تا وقتی رتبه، زمان و قلمرو هر دو منبع با Span قابل مشاهده حل نشده، claim وابسته `Blocked` یا `Qualified` می‌ماند؛ انتخاب خاموش یکی از دو متن ممنوع است.
