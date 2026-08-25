# v2 question/workflow supplement
`SOURCE-ID: ILS2-WORKFLOW-001`

Compile atomic questions; route only to the 48-record registry. Preserve parent/owner/materiality. Log required gate/edge sets and bounded budgets. No ad-hoc workflow or silent fan-out. The 14 RC2 operational workflows are used only when their distinct inputs, risks and completion contracts are triggered.


---

## Inherited v1.2.2 domain playbook (preserved)

---
SOURCE-ID: ILS-ROUTER-001
CANONICAL-FILENAME: 02-LEGAL-ONTOLOGY-ROUTER-PIPELINE-DEPTH.md
VERSION: 1.2.2
DOMAIN: Routing
ROLE: Legal ontology, document-type router, specialist routing and depth selection
DEPENDS-ON: ILS-CORE-001, ILS-SOURCE-001
STATUS: candidate
OFFICIAL-SOURCE-REQUIRED: true
LAST-HUMAN-REVIEW: pending
LIVE-ACCEPTANCE: pending
---

# Router حقوقی و عمق تحلیل

## Router Record

```text
CASE-ID:
USER-INTENT: Lookup | Guidance | Analysis | Review | Draft | Compare
DOCUMENT-TYPE:
PRIMARY-DOMAIN:
SECONDARY-DOMAINS:
ACTORS-AND-ROLES:
ENTITY-IDS:
ROLE-AT-EVENT:
INSTITUTION:
PROCEDURAL-STAGE:
REQUESTED-REMEDY:
URGENCY:
EVENT-DATE:
EVIDENCE-TYPES:
DEPTH:
PRIMARY-SOURCE-ID:
SUPPORTING-SOURCE-IDS:
RESIDUAL-DOMAIN:
SPECIALIST-REQUIRED:
ROUTING-BLOCKER:
```

## DOCUMENT-TYPE-ROUTER

- ابلاغیه، اخطاریه، احضاریه، اجراییه → `ILS-EVID-001 + ILS-PROC-001` و در اجرا `ILS-ENF-001`.
- دادخواست و شکواییه → `ILS-DRAFT-001` همراه Source مدنی یا کیفری.
- لایحه و اظهارنامه → Issue-response در `ILS-DRAFT-001` و Source ماهوی مرتبط.
- رأی، دادنامه و قرار → مرور ۱۶مرحله‌ای `ILS-EVID-001` و مسیر اعتراض `ILS-PROC-001`.
- نظریه کارشناسی یا پزشکی قانونی → `ILS-MED-001`؛ اصالت و زنجیره سند با `ILS-EVID-001`.
- قرارداد، الحاقیه و صورت‌جلسه → `ILS-CPO-001` و در شرکت `ILS-COMM-001`.
- سند رسمی یا عادی → `ILS-EVID-001 + ILS-CPO-001`؛ ثبت/اجرا با `ILS-ENF-001`.
- تصمیم اداری، انتظامی یا استخدامی → `ILS-ADMIN-001` یا `ILS-PROF-001`.
- صوت، پیام، تصویر و داده دیجیتال → `ILS-EVID-001`؛ اگر فعل سایبری/جعل/حریم خصوصی مطرح است `ILS-TECH-001`.

## انتخاب DEPTH

- `DEPTH-0`: بازیابی دقیق و محدود؛ بدون تحلیل پرونده یا تعمیم.
- `DEPTH-1`: راهنمایی عمومی با بیان فرض‌ها و یک گام امن؛ مناسب ریسک پایین.
- `DEPTH-2`: ماتریس واقعیت، عناصر، ادله، دفاع و راهکار برای پرونده عادی.
- `DEPTH-3`: رأی یا اعتراض، خطر آزادی، کیفری مهم، دیه/پزشکی/نظامی، خسارت سنگین، مهلت نزدیک، تعارض جدی سند یا ادله.

DEPTH-3 باید این ده لنز تحلیلی را آشکار و سپس خروجی ۱۶ Pass قابل‌مشاهدهٔ `ILS-DRAFT-001` را کامل کند: واقعیت/زمان؛ موضع کاربر؛ موضع طرف مقابل؛ نگاه مرجع نخستین؛ نگاه مرجع اعتراض؛ ادله/کارشناسی؛ صلاحیت/تشریفات؛ مسیرهای موازی؛ راهکار/اجرا؛ ریسک آینده.

`GATE-TEN-LENS` و `GATE-SIXTEEN-PASS` دو Gate مستقل‌اند. تکمیل ۱۶ Pass، Ten-Lens را تکمیل نمی‌کند و تکمیل Ten-Lens، ۱۶ Pass را تکمیل نمی‌کند. در DEPTH-3 هر دو باید status مستقل و observable داشته باشند و هرکدام مفقود/ناقص باشد `PRE-DRAFT-INTEGRITY: FAIL` و Draft وابسته Block می‌شود. موضع طرف مقابل در Ten-Lens نیز جای `ADVERSARIAL-REVIEW` مستقل را نمی‌گیرد.

## نقشه تخصصی

| نشانه اصلی | Source مسئول |
|---|---|
| آیین دادرسی مدنی و ایرادات شکلی | ILS-CIVIL-001 |
| قرارداد، ملک، تعهد و خسارت | ILS-CPO-001 |
| خانواده، ارث و امور حسبی | ILS-FAMILY-001 |
| شرکت، چک، بانک و ورشکستگی | ILS-COMM-001 |
| کار، تأمین اجتماعی، اداری، مالیات، گمرک | ILS-ADMIN-001 |
| تحقیقات و دادرسی کیفری | ILS-CRIM-001 |
| عناصر جرایم اشخاص، اموال و اقتصاد | ILS-OFFENCE-001 |
| جعل، سایبر، حریم خصوصی، رسانه و مالکیت فکری | ILS-TECH-001 |
| مسئولیت مقام عمومی و حرفه حقوقی | ILS-PROF-001 |
| نظامی، پلیس، امنیتی، روحانیت و وضعیت خاص | ILS-SPECIAL-001 |
| پزشکی، دیه، تصادف و کارشناسی | ILS-MED-001 |
| اجرا، ثبت، ADR و دستور فوری | ILS-ENF-001 |

## Entity and Role Resolution

Entity Registry مرجع در `ILS-CORE-001` است. Router نباید از نام مشابه، عنوان شغلی یا نمایندگی فعلی، وحدت هویت یا اختیار در تاریخ گذشته را نتیجه بگیرد. هر conflict در alias، role-at-event یا authority-basis باید با `ENTITY-ID` جدا و `Routing pending` نمایش داده شود.

## Residual-domain and Blind-spot Route

این حوزه‌ها را دست‌کم در sweep اولیه تشخیص بده: حقوق اساسی و آزادی‌های عمومی؛ تابعیت/مهاجرت/حقوق بین‌الملل خصوصی؛ مصرف‌کننده/رقابت/اوراق و بازار سرمایه؛ شهرداری/ساخت‌وساز/شهرسازی و کاربری زمین؛ محیط‌زیست/منابع طبیعی/آب/کشاورزی؛ آموزش و انضباط دانشگاهی؛ انرژی/نفت‌وگاز/معدن/مخابرات؛ حمل‌ونقل/هوانوردی/دریایی/لجستیک؛ تدارکات و قرارداد عمومی؛ تعاونی/وقف/میراث فرهنگی.

```text
RESIDUAL-DOMAIN:
PRIMARY-ISSUE:
POSSIBLE-SOURCE:
AVAILABLE-INTERNAL-COVERAGE:
OFFICIAL-SOURCE-REQUIRED:
SPECIALIST-REQUIRED:
KNOWN-GAP:
SAFE-NEXT-STEP:
```

Route-only پوشش ماهوی نیست. اگر Source داخلی کفایت ندارد، نتیجه تخصصی متوقف، شکاف با `ILS-MANIFEST-001` ثبت و فقط منبع رسمی/متخصص و گام امن معرفی شود.

## کنترل چندحوزه‌ای

یک Primary Source تعیین و Sourceهای پشتیبان را با پرسش مشخص فراخوانی کن؛ چندحوزه‌ای بودن مجوز کپی یا ادغام بدنه‌ها نیست. اختلاف قراردادی همراه ادعای جعل، هم‌زمان به `ILS-CPO-001` برای اثر مدنی، `ILS-TECH-001` برای عناصر جعل و `ILS-EVID-001` برای اصالت می‌رود؛ هیچ مسیر، دیگری را پیشاپیش اثبات نمی‌کند.

## خطاهای Router

از عنوان شغلی، لباس، نام مرجع یا نتیجه زیان‌بار، صلاحیت یا مسئولیت را حدس نزن. نبود سند، تاریخ واقعه، مرحله یا خواسته را با سؤال محدود تکمیل کن. اگر Primary Source قابل‌تعیین نیست، خروجی `Routing pending` باشد و Draft نهایی تولید نشود.

## خروجی

`ROUTING-DECISION | ENTITY/ROLE-STATUS | DEPTH-JUSTIFICATION | SELECTED-SOURCES | NON-SELECTED-NEARBY-SOURCES | RESIDUAL/GAP | SPECIALIST-NEED | REQUIRED-FACTS | URGENCY-ACTION | BLOCKERS`
