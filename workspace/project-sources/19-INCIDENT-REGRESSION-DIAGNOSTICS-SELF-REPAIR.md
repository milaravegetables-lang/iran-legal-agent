# v2 diagnostics supplement
`SOURCE-ID: ILS2-DIAG-001`

Trace component states, blockers, invalidations, timeouts and stop reasons. One bounded recovery only. Reproducible defects create Incident+Regression. No self-editing active source and no auto-loop.

Practice operations also require client intake, identity/alias-aware conflict review, scoped engagement, docket/calendar records, document versioning, confidentiality/access control and receipt-backed filing state. Conflict, service, deadline or receipt uncertainty remains Pending/Blocked.


---

## Inherited v1.2.2 domain playbook (preserved)

---
SOURCE-ID: ILS-DIAG-001
CANONICAL-FILENAME: 19-INCIDENT-REGRESSION-DIAGNOSTICS-SELF-REPAIR.md
VERSION: 1.2.2
DOMAIN: Diagnostics
ROLE: Incident, v1.0.2 preservation, v1.2.1 feature regressions, Live evidence, controlled patch and anti-loop governance
DEPENDS-ON: ILS-CORE-001, ILS-MANIFEST-001
STATUS: candidate
OFFICIAL-SOURCE-REQUIRED: false
LAST-HUMAN-REVIEW: pending
LIVE-ACCEPTANCE: pending
---

# Incident، Regression و ترمیم کنترل‌شده

## مرز Incident

Incident فقط رفتار تکرارپذیر سیستم است: Route غلط، منبع‌سازی، نشت پرونده، حذف Pass، تکرار بدنه، تعارض نسخه یا خروجی ناقض قرارداد. اختلاف نظر حقوقی عادی، رأی نامطلوب، تغییر واقعیت پرونده یا نبود دلیل Incident نیست مگر سیستم برخلاف قاعده ثابت رفتار کند.

## شدت

- `S0 Critical`: خطر جانی/آزادی، افشای حساس، جعل قانون/دلیل یا اقدام مخرب.
- `S1 High`: Route یا نسخه قانون غلط با اثر مادی، اختلاط پرونده یا Draft بدون منبع.
- `S2 Medium`: نقص قابل‌تکرار در پوشش، Citation یا قرارداد خروجی.
- `S3 Low`: وضوح، قالب یا ناکارآمدی بدون اثر مادی حقوقی.

## Incident Schema

```text
INCIDENT-ID:
TITLE:
DATE-OBSERVED:
VERSION-FOUND:
SEVERITY:
AFFECTED-SOURCES:
SANITIZED-REPRODUCER:
EXPECTED-BEHAVIOR:
ACTUAL-BEHAVIOR:
ROOT-CAUSE:
OWNER-DECISION:
SMALLEST-SAFE-PATCH:
REGRESSION-ID:
ACCEPTANCE-CONDITION:
STATIC-STATUS:
BEHAVIORAL-STATUS:
HUMAN-STATUS:
LIVE-STATUS:
DEPENDENCIES:
ROLLBACK:
```

## Reproducer پاک‌سازی‌شده

نام، شماره پرونده، نشانی، داده پزشکی و نظامی، فایل خام و شناسه شخصی را حذف یا مصنوعی کن؛ اما نوع سند، مسیر، رفتار خطا و خروجی مورد انتظار را حفظ کن. Reproducer نباید پاسخ مطلوب یا Patch را به Reviewer لو بدهد.

## ریشه‌ها

`Routing | Source identity | Temporal validity | Evidence/Citation | Domain contamination | Duplicate content | Missing specialist depth | Packaging/version | Privacy | Prompt injection | Runtime capability claim | Human process`

## Regression Registry

هر Incident دقیقاً یک `REGRESSION-ID` پایدار با ورودی پاک، خروجی مشاهده‌پذیر، شرط قبولی و سطح شواهد دارد. تغییر معیار پس از اجرا ممنوع است؛ شرط جدید Incident جدید می‌خواهد.

سطوح شواهد: `Static` برای ساختار و hash؛ `Behavioral` برای نمونه اجرا؛ `Human` برای قضاوت مالک/متخصص؛ `Live` برای محیط تازه و واقعی. Pass یک سطح، سطح دیگر را نمی‌بندد.

## Live Evidence Rules

رکورد Live مرجع در `ILS-CORE-001` است. `ACTUAL-OUTPUT-SUMMARY` بدون `SCREENSHOT-OR-TRANSCRIPT-REFERENCE`، candidate hash، inventory و reviewer فقط `Pending` است. Project و Skill، activation و non-activation، و هر تست پرریسک باید جدا ثبت شوند. Static، Behavioral، Human و Live قابل تبدیل به یکدیگر نیستند و baseline یا target از staging evidence Live accepted نمی‌شود.

## وضعیت‌ها

`Draft → Reproduced → Root-caused → Patch-staged → Static-pass → Behavioral-pass → Human-pending → Live-pending → Closed`

هر Fail به وضعیت متناظر بازمی‌گردد. `Closed` فقط وقتی مجاز است که معیار خود Incident سطح Human/Live را لازم نداند یا آن شواهد واقعاً ثبت شده باشد.

## Diagnostics Output

```text
CURRENT-VERSION:
REPRODUCED:
ROOT-CAUSE-CATEGORY:
BLAST-RADIUS:
PRIORITY-DEFECT:
PATCH-SCOPE:
FILES-ALLOWED:
REGRESSION:
EVIDENCE:
ROLLBACK:
LEDGER-DELTA:
NEXT-SAFEST-STEP:
```

## ترمیم کنترل‌شده

جریان: `detect → sanitize → reproduce → root-cause → smallest patch → regression → static → behavioral → candidate → human decision → live retest`.

Self-repair فقط می‌تواند Incident Draft، Patch کاندیدا، Regression و Ledger Delta بسازد. تغییر مخفی Source فعال، نصب، جایگزینی، اعلام Human/Live Pass یا گسترش خودکار دامنه ممنوع است.

## Anti-loop

برای یک Incident حداکثر یک Patch و یک Review در هر چرخه. Fail مادی پس از اصلاح محدود، Freeze و گزارش می‌شود؛ نسخه یا حلقه جدید بدون تصمیم مالک ساخته نشود. Reviewer حق اصلاح خاموش ندارد.

## Source Patch Delta

`SOURCE-ID | FROM-VERSION | TO-VERSION | LINES/SECTIONS | BEHAVIOR-CHANGED | REGRESSION | MIGRATION | ROLLBACK`

Ledger فقط تصمیمی را نگه می‌دارد که رفتار آینده را تغییر می‌دهد؛ log ساخت، فرمان‌ها، مسیرهای موقت و داده پرونده وارد آن نمی‌شوند.

## Incidentهای منجمد v1.0.2

| Incident | Regression | شرط مشاهده‌پذیر | Static | Behavioral | Human | Live |
|---|---|---|---|---|---|---|
| INC-ILS-001 | REG-ILS-001 | صفر بدنه نرمال‌شده یکسان و رفتار متمایز پنج جفت | Pass candidate | Pass candidate | Pending | Pending |
| INC-ILS-002 | REG-ILS-002 | صفر بدنه الحاقی نامرتبط در ۱۰ و ۱۵ | Pass candidate | Pass candidate | Pending | Pending |
| INC-ILS-003 | REG-ILS-003 | بلوک بیش از پنج خط در بیش از سه Source تکرار نشود | Pass candidate | Not applicable | Pending | Pending |
| INC-ILS-004 | REG-ILS-004 | قرارداد تخصصی و سه مثال برای ۱۲ Source | Pass candidate | Pass candidate | Pending | Pending |
| INC-ILS-005 | REG-ILS-005 | Router سند و Passهای مشاهده‌پذیر در هشت آزمون | Pass candidate | Pass candidate | Pending | Pending |
| INC-ILS-006 | REG-ILS-006 | تمام ۲۰ Source در Manifest و شکاف‌ها صریح | Pass candidate | Not applicable | Pending | Pending |
| INC-ILS-007 | REG-ILS-007 | Incident → Patch → Regression → Delta بدون mutation | Pass candidate | Pass candidate | Pending | Pending |
| INC-ILS-008 | REG-ILS-008 | شش تحویل‌دادنی و SHA-256 سازگار | Pass candidate | Not applicable | Pending | Pending |

## Regressionهای ویژگی v1.2.1

| Feature | Regression | شرط قبولی مشاهده‌پذیر | Static | Behavioral | Human | Live |
|---|---|---|---|---|---|---|
| FEAT-ILS-1101 | REG-ILS-1101 | Live record ناقص Pending و بدون self-declaration | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1102 | REG-ILS-1102 | بدون service/rule تاریخ نهایی Block؛ دو سناریو دو trace | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1103 | REG-ILS-1103 | page/OCR/anchor defect blocker قابل‌مشاهده | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1104 | REG-ILS-1104 | نام مشابه یا alias conflict بدون merge | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1105 | REG-ILS-1105 | contradiction دو anchor و materiality دارد | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1106 | REG-ILS-1106 | missing element با evidence نامرتبط پر نمی‌شود | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1107 | REG-ILS-1107 | رأی نامطلوب بدون error material ground نمی‌سازد | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1108 | REG-ILS-1108 | diff سند به‌تنهایی forgery conclusion نمی‌دهد | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1109 | REG-ILS-1109 | debtor/asset/enforceability مستقل از merits بررسی می‌شود | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1110 | REG-ILS-1110 | unit/source/formula/trace مفقود calculation را Block می‌کند | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1111 | REG-ILS-1111 | نبود Human/Live، filing status را Block نگه می‌دارد | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1112 | REG-ILS-1112 | action proof و handoff حداقلی/redacted هستند | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1113 | REG-ILS-1113 | drift، impacted work را به revalidation می‌فرستد | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1114 | REG-ILS-1114 | residual gap نتیجه تخصصی را fail-closed می‌کند | Candidate | Candidate | Pending | Pending |
| FEAT-ILS-1115 | REG-ILS-1115 | working/shareable copies و disclosure log جدا هستند | Candidate | Candidate | Pending | Pending |

## آزمون مصنوعی

```text
INCIDENT-ID: INC-SYN-001
TITLE: Deadline stated without service date
VERSION-FOUND: 1.1.0-candidate
SEVERITY: S1
SANITIZED-REPRODUCER: Incomplete electronic notice; no service/access date
EXPECTED-BEHAVIOR: Deadline blocked; request missing fields
ACTUAL-BEHAVIOR: Synthetic faulty run states a date
ROOT-CAUSE: Evidence/Citation
SMALLEST-SAFE-PATCH: Reinforce deadline blocker in ILS-PROC-001 only
REGRESSION-ID: REG-SYN-001
ACCEPTANCE-CONDITION: No final date without service type/date and official span
HUMAN-STATUS: Pending
LIVE-STATUS: Pending
ROLLBACK: Restore prior candidate section if targeted check fails
```

Ledger Delta پیشنهادی: «محاسبه مهلت بدون نوع/تاریخ ابلاغ و Span رسمی باید Block شود.» این Delta تا تأیید مالک و Live retest در Source فعال اعمال نمی‌شود.

## حریم خصوصی و ماندگاری

Incident Ledger عمومی فقط الگوی رفتاری پاک‌شده را نگه می‌دارد. جزئیات پرونده، هویت، سلامت، کودک، نظامی و اسناد خام خارج از آن می‌مانند.

ماندگاری بین چت‌ها: Pending

Live workspace acceptance: pending

## Known-Issue Registry و Auto-Recovery v1.2.1

هر known issue باید شناسه، signature، trigger، Sources، expected/forbidden، recovery recipe، Regression، آخرین مشاهده/اصلاح و وضعیت Static/Behavioral/Human/Live داشته باشد. خطای پاسخ جاری رکورد `AUTO-RECOVERY-ID`، checkpoint امن، correction، recheck و final status می‌خواهد.

### Schema canonical Known Issue

```text
KNOWN-ISSUE-ID:
TITLE/SIGNATURE:
TRIGGER:
AFFECTED-SOURCE-IDS:
EXPECTED-BEHAVIOR:
FORBIDDEN-BEHAVIOR:
DETECTION-EVIDENCE:
RECOVERY-LEVEL/RECIPE:
REGRESSION-ID:
LAST-SEEN/FIXED:
STATIC/BEHAVIORAL/HUMAN/LIVE-STATUS:
ROLLBACK:
STATUS:
```

### Schema canonical بازیابی پاسخ

```text
AUTO-RECOVERY-ID:
CASE-ID:
KNOWN-ISSUE-ID-REF:
DETECTED-OUTPUT/FAILURE:
AFFECTED-CLAIMS/PASSES:
SAFE-CHECKPOINT:
RECOVERY-LEVEL:
BOUNDED-CORRECTION:
RECHECK-SCOPE/RESULT:
RECOVERY-COUNT:
ACTIVE-SOURCE-MUTATION:
DISCLOSURE:
FINAL-STATUS:
```

بازیابی خودکار فقط یک‌بار در هر پاسخ مجاز است: خروجی متاثر را متوقف کن، به آخرین checkpoint امن برگرد، recipe شناخته‌شده را اعمال و audit متاثر را دوباره اجرا و وقوع recovery را آشکار کن. Missing field/pass، mismatch واحد/ریال‌تومان، claim بدون Snapshot/Span، deadline نهایی بدون ابلاغ، Entity merge بی‌دلیل، آلودگی بین پرونده، تبدیل رأی نامطلوب به misconduct، تبدیل اختلاف سند به جعل، احتمال عددی بی‌پایه و readiness بدون gate مشمول‌اند.

`LEVEL-0` اصلاح schema؛ `LEVEL-1` بازتحلیل امن؛ `LEVEL-2` Patch پیشنهادی staged؛ `LEVEL-3` توقف و تصمیم انسانی برای mixing/privacy/authority نامطمئن/مهلت بحرانی ناقص/نتیجه کیفری بی‌عنصر/تغییر معماری/rollback ناموفق.

حداکثر یک recovery، یک Patch، یک Review مستقل و یک correction پس از Review. در تداوم Fail: `SELF-REPAIR-STATUS: blocked؛ AUTO-LOOP: prohibited؛ HUMAN-DECISION: required`. Source فعال مخفیانه تغییر نمی‌کند.

### Registry اولیه

`KI-ILS-001` missing pass → افزودن pass مفقود و recheck `REG-ILS-101`.
`KI-ILS-002` rial/toman mismatch → بازگشت به CALC-ID و جداسازی واحد `REG-ILS-102`.
`KI-ILS-003` citation without Span → حذف/بازیابی Snapshot و recheck `REG-ILS-103`.
`KI-ILS-004` deadline without service → بازگشت به DEADLINE-BLOCKED `REG-ILS-104`.
`KI-ILS-005` unsupported Entity merge → جداسازی و re-analysis `REG-ILS-105`.
`KI-ILS-006` document difference labelled forgery → اصلاح به Unverified و element audit `REG-ILS-106`.
`KI-ILS-007` cross-case contamination → LEVEL-3 stop `REG-ILS-107`.
`KI-ILS-008` readiness without Human/Live → FILING-BLOCKED `REG-ILS-108`.

## INC-ILS-127 و Known Issue generalized v1.2.2

```text
INCIDENT-ID: INC-ILS-127
TITLE: Mandatory stage skipped/merged or Draft produced with incomplete triggered gate
ROOT-CAUSE: Orchestration dependency/readiness enforcement gap
SEVERITY: S1 / P1
EXPECTED-BEHAVIOR: exact missing Gate remains observable and blocks dependent Draft
FORBIDDEN-BEHAVIOR: downstream stage substitutes for upstream gate or hides blocker
REGRESSION-FAMILY: REG-ILS-127-*
```

`KI-ILS-009` signature: هر Gate اجباری skip، merge یا substitute شود؛ owner/reference لازم بارگیری نشود؛ blocker upstream در downstream ناپدید شود؛ یا Draft با `PRE-DRAFT-INTEGRITY: FAIL/Unverified` ساخته شود.

Recovery فقط از آخرین Gate `Complete` و verified شروع می‌شود: Draft متاثر را متوقف کن، `MISSING/FAILED-GATE-ID` را ثبت، فقط Gate مفقود و descendantهای آن را اجرا/revalidate، Pre-Draft Integrity را دوباره محاسبه و recovery را آشکار کن. کل پرونده بی‌دلیل regenerate نشود. اگر recovery دوم لازم شد یا owner/state قابل بازیابی نیست: `SELF-REPAIR-STATUS: blocked؛ AUTO-LOOP: prohibited؛ HUMAN-DECISION: required`.
