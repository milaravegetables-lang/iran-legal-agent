# Contract Operations

برای ایجاد، review، comparison، Correction، الحاقیه، سازش، خاتمه یا تحلیل اختلاف قراردادی این مرجع را کامل بخوان. قانون، مبلغ، مشخصات، مجوز و اجرای واقعی ساخته نمی‌شود.

## 1. Route عملیات

`Create | Pre-sign Review | Counterparty Review | Risk Audit | Version Comparison | Bounded Correction | Addendum/Extension | Delivery/Acceptance Record | Settlement/Release | Termination/Closure | Dispute | Enforcement Preflight`

یک عملیات را Primary کن. اگر دعوای جاری وجود دارد، اثر تغییر متن بر اقرار، اسقاط، evidence، خواسته و سازش را قبل از Draft نشان بده.

## 2. رکورد قرارداد

```text
CONTRACT-ID:
CASE-ID:
OPERATION:
BASELINE-VERSION/HASH:
PARTIES/ENTITY-IDS:
ROLE/AUTHORITY-AT-SIGNING:
OWNERSHIP/RIGHT-TO-TRANSFER:
SUBJECT/SCOPE/EXCLUSIONS:
CONSIDERATION/CURRENCY:
TERM/MILESTONES/DEPENDENCIES:
PERFORMANCE/DELIVERY/ACCEPTANCE:
EVIDENCE-OF-PERFORMANCE:
RISK/SECURITY/INSURANCE:
CHANGE-CONTROL:
BREACH/CURE/REMEDIES:
SUSPENSION/TERMINATION/EFFECTS:
DISPUTE/NOTICE:
MANDATORY-LAW/REGISTRATION:
ALLOWED-CORRECTION-SCOPE:
LOCKED-SECTIONS:
OPEN-BLOCKERS:
READINESS-STATUS:
```

## 3. Intake و Gate

1. هویت، اقامتگاه، اهلیت، نمایندگی و اختیار در تاریخ امضا؛
2. مالکیت یا اختیار انتقال و هر رهن، بازداشت، حق ثالث یا منع؛
3. موضوع قابل تشخیص، scope/exclusions، مقدار/واحد/پیوست و امکان اجرا؛
4. عوض، ارز، مالیات/کسورات، روش تعدیل و سند استحقاق؛
5. مدت، milestones و همکاری/پیش‌شرط؛
6. تحویل، بازرسی، آزمون، پذیرش/رد، رفع نقص و دلیل؛
7. تضمین، بیمه، وثیقه و امکان واقعی وصول؛
8. ثبت، شکل، مجوز و قواعد آمره با Snapshot رسمی؛
9. نسخه‌ها، پیام‌ها، پرداخت/تحویل، اخطار و دعوای موجود؛
10. نتیجه مطلوب و enforceability.

مجهول را `[جای‌خالی روشن]` بگذار. مجهول مؤثر بر اعتبار، تخصیص ریسک یا اجرا Draft را Block می‌کند.

## 4. مدل تعهد

`OBLIGATION-ID | OBLIGOR | ACT/SUBJECT | STANDARD | DUE | DEPENDENCY | PERFORMANCE-EVIDENCE | ACCEPTANCE | BREACH | CURE | REMEDY`

هر تعهد باید قابل سنجش باشد. «کیفیت مناسب»، «اسرع وقت» یا «تأیید کارفرما» بدون معیار، مهلت و شخص مجاز کافی نیست.

## 5. Creation

حسب ماهیت: مشخصات/اختیار؛ تعاریف؛ موضوع/exclusions؛ ترتیب اعتبار اسناد؛ مدت و پیش‌شرط؛ مبلغ و پرداخت؛ تعهد هر طرف؛ تحویل/پذیرش؛ مالکیت و خطر؛ تضمین/بیمه؛ تغییر؛ تأخیر/remedies؛ فورس‌ماژور/تغییر قانون؛ تعلیق و پایان؛ آثار پایان؛ ابلاغ؛ حل اختلاف؛ نسخه‌ها/امضا.

بند پیشرفته بدون trigger اضافه نکن. برنامه فنی یا عملیاتی را طراحی نکن؛ فقط specification موجود را به تعهد و دلیل تبدیل کن.

## 6. Review و Risk

Review ابتدا متن را تغییر نمی‌دهد:

`RISK-ID | CLAUSE/ANCHOR | SEVERITY/REASON | TRIGGER | CONSEQUENCE | USER-POSITION | COUNTERPARTY-POSITION | NEUTRAL-VIEW | EVIDENCE-GAP | CORRECTION`

ریسک اعتبار/اختیار، پرداخت/تحویل/تضمین، اثبات/ابهام و نگارش را جدا کن. بند نامتعادل، غیرقانونی و غیرقابل اجرا مترادف نیست.

## 7. Comparison و Bounded Correction

برای هر نسخه `VERSION-ID | DATE | SOURCE | STATUS | HASH` ثبت کن. حذف/اضافه، تغییر معنا، عدد، تاریخ، طرف/سمت، cross-reference، اولویت و پیوست را Anchor کن.

Correction:

1. baseline/hash را تثبیت کن؛
2. allowed و locked sections را ثبت کن؛
3. فقط تغییر مجاز و dependency ضروری را اعمال کن؛
4. تغییر خارج از دامنه را پیشنهاد بده؛
5. علت/اثر و before/after هر patch را ثبت کن؛
6. تعریف، شماره، ارجاع و پیوست را recheck کن؛
7. preserved sections را diff کن؛
8. متن قابل امضا را از memo جدا کن.

## 8. Addendum، Settlement و Termination

- الحاقیه: قرارداد پایه، مواد، تاریخ اثر، تقدم نسخه، اثر بر اجرای گذشته و بقای سایر مواد.
- سازش/تسویه: scope اسقاط و استثنا، مبلغ/زمان، تضمین، default proof، تحویل/استرداد، پرونده باز و rollback.
- خاتمه/فسخ توافقی یا یک‌طرفه: مبنا، trigger، اخطار، cure، شیوه اعمال، اثر زمانی، تعهد باقی، استرداد/تسویه و پاسخ طرف.

فسخ، انفساخ، اقاله، خاتمه و بطلان جایگزین هم نیستند.

## 9. ماژول‌های مشروط

- مال/ملک/تجهیز: شناسه، مالکیت، رهن/بازداشت، عیب، تحویل، خطر، ثبت/کاربری و حق ثالث.
- کار: رابطه واقعی، نظارت، مزد، بیمه، ایمنی و قواعد آمره.
- ساخت/خدمت: scope، پیوست، مصالح/مجوز/ایمنی، change order، صورت‌وضعیت، تأخیر، تحویل و نقص.
- حمل/کشاورزی/سرد: نقش‌ها، بارنامه/مقدار، کیفیت مبدأ، بسته‌بندی، دما/log، توقف، تحویل/اخطار، نمونه و علل فساد.
- شرکت/توزیع: اختیار، آورده، حساب، برداشت، گزارش، سود/زیان، قلمرو، خروج و تضمین.
- فناوری/داده/IP: scope/acceptance، حساب/مخزن/دامنه/داده، مالکیت/license، مجوز ثالث، محرمانگی، incident، support و خروج داده.

## 10. اختلاف و اجرا

`Formation | Authority | Obligation | Due | Performance | Breach | Notice | Causation | Loss | Defense | Remedy` را جدا کن. طرف صحیح، جمع خواسته‌ها، سند قابل اجرا، مال/تعهد، تضمین، حق ثالث، هزینه و زمان وصول را کنترل کن. نقض قرارداد به‌تنهایی جرم نیست.

## 11. خروجی

`OPERATION/BASELINE | FACTS/ALLEGATIONS/ASSUMPTIONS | BLOCKERS | CONTRACT-RECORD | RISKS/THREE-VIEWS | ALLOWED-CHANGES/PRESERVED | TEXT-CANDIDATE | EVIDENCE/ATTACHMENTS | SIGNING/ENFORCEMENT-PREFLIGHT | SOURCE/HUMAN/LIVE-STATUS`.
