# Source Authority and Temporal Validity

## زنجیره منبع

منبع را بر اساس مقام صادرکننده و اثر واقعی رتبه‌بندی کن:

- A: قانون اساسی، قانون، مقرره الزام‌آور معتبر، روزنامه رسمی، رأی وحدت رویه یا رأی هیأت عمومی در حدود اثر.
- B: بخشنامه، دستورالعمل، نظریه یا تصمیم رسمی در حدود صلاحیت.
- C: منبع دانشگاهی/حرفه‌ای برای تبیین.
- D: خبر، snippet، بازنشر و PDF بی‌هویت فقط برای کشف.

دسترسی به دامنه رسمی، اعتبار رکورد خاص را ثابت نمی‌کند. عنوان، نوع، مرجع، تاریخ تصویب/انتشار/اثر، وضعیت اصلاح/نسخ، قواعد انتقالی و Span مرتبط را بازیابی کن. در ایران از سامانه ملی قوانین و مقررات، پایگاه ملی اطلاع‌رسانی قوانین، روزنامه رسمی و تارنمای رسمی مرجع صادرکننده برحسب نوع سند استفاده کن.

## رکورد

`LEGAL-ID | TITLE | TYPE | ISSUER | ADOPTION | PUBLICATION | EFFECTIVE-FROM/TO | STATUS | AMENDS/REPEALS | TRANSITIONAL | OFFICIAL-URL | RETRIEVED-SPAN | RANK | VERIFIED-AT`

برای پرونده نیز `EVENT-DATE | FILING-DATE | SERVICE-DATE | DECISION-DATE | APPLICABLE-VERSION` را جدا نگه دار. اگر نسخه‌ها تعارض دارند و قاعده انتقالی بازیابی نشده است، نتیجه `Blocked — temporal version unresolved` باشد.

## Source Snapshot

`SOURCE-SNAPSHOT-ID | LEGAL-ID | CANONICAL-TITLE | ISSUING-AUTHORITY | OFFICIAL-URL | RETRIEVED-AT | CONTENT-HASH | ARTICLE/SPAN | PUBLICATION-DATE | EFFECTIVE-FROM/TO | AMENDMENT/REPEAL-STATUS | SNAPSHOT-AVAILABILITY | VERIFICATION-STATUS`

URL به‌تنهایی رکورد پایدار نیست. نبود hash یا متن کامل باید در availability و confidence دیده شود.

## Drift and Revalidation

`CHANGE-ID | OLD-SNAPSHOT | NEW-SNAPSHOT | CHANGE-TYPE | CHANGED-SPAN | EFFECTIVE-DATE | AFFECTED-CLAIMS | AFFECTED-DRAFTS | AFFECTED-REGRESSIONS | REVALIDATION-REQUIRED | OWNER-ACTION`

نتیجه قبلی را خاموش تغییر نده. اثر تغییر بر گذشته، آینده و وضعیت انتقالی را جدا کن و تحلیل یا Draft متاثر را تا revalidation، `Stale/Blocked` نگه دار.

## Claim Evidence

`CLAIM-ID | CLAIM | LEGAL-ID | SPAN | EVENT-DATE | VERSION | RANK | SUPPORT: Direct/Partial/Inferential/Contradictory | DECISION: Accept/Limit/Qualify/Remove/Block`

مهلت، مبلغ، درصد، مجازات، صلاحیت، تعرفه، ساختار مرجع و رویه اجرایی همیشه بازیابی زنده می‌خواهند.

## تعارض منبع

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

تا وقتی authority، زمان و قلمرو با Span حل نشده، claim وابسته محدود یا Block است؛ انتخاب خاموش یک متن ممنوع است.
