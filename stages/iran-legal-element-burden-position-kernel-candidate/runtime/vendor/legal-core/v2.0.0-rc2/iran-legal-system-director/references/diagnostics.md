# Controlled Diagnostics

Incident فقط خطای تکرارپذیر Skill است، نه اختلاف عادی پرونده یا رأی نامطلوب.

## Schema

`INCIDENT-ID | DATE | VERSION | SEVERITY | AFFECTED-AREA | SANITIZED-REPRODUCER | EXPECTED | ACTUAL | ROOT-CAUSE | OWNER-DECISION | SMALLEST-PATCH | REGRESSION-ID | ACCEPTANCE | STATIC | BEHAVIORAL | HUMAN | LIVE | ROLLBACK`

شدت: S0 خطر/افشا/جعل؛ S1 اثر حقوقی مادی؛ S2 نقص پوشش یا استناد؛ S3 قالب/کارایی.

## جریان

`detect → sanitize → reproduce → root-cause → smallest patch → regression → static check → behavioral check → candidate → human decision → live retest`

حداکثر یک Patch و یک Review در هر چرخه. Fail بعدی را Freeze و گزارش کن. active Skill/Source را تغییر نده، Human/Live را نساز و داده پرونده را در Ledger نگه ندار.

## Live Acceptance

```text
LIVE-RUN-ID:
SURFACE:
PLAN/WORKSPACE:
DATE-TIME:
BASELINE-BACKUP:
CANDIDATE-HASH:
INVENTORY-RESULT:
TEST-ID:
INPUT:
EXPECTED-OBSERVABLE-FIELDS:
ACTUAL-OUTPUT-SUMMARY:
PASS/FAIL/PENDING:
SCREENSHOT-OR-TRANSCRIPT-REFERENCE:
INCIDENT-ID:
ROLLBACK-STATUS:
REVIEWER:
```

inventory، routing، review، deadline/citation blocking، case isolation، activation و non-activation جدا ثبت شوند. نبود candidate hash یا transcript/screenshot وضعیت را Pending نگه می‌دارد. Static/Behavioral/Human هیچ‌کدام Live Pass نیستند.

## v1.2.1 Regression Boundary

برای هر `FEAT-ILS-1101` تا `FEAT-ILS-1115` یک Regression پایدار با fixture پاک‌شده، observed output و شرط قبولی نگه دار. معیار را پس از اجرا تغییر نده. یک defect مادی فقط یک bounded correction و targeted recheck دارد؛ general review دوم یا loop نسخه ممنوع است.

Ledger فقط تصمیم رفتاری پاک‌شده را می‌پذیرد: `Version | Decision | Reason | Regression | Status | Rollback`.

ماندگاری بین چت‌ها: Pending


## Known-Issue Registry و Auto-Recovery v1.2.1

هر known issue باید شناسه، signature، trigger، Sources، expected/forbidden، recovery recipe، Regression، آخرین مشاهده/اصلاح و وضعیت Static/Behavioral/Human/Live داشته باشد. خطای پاسخ جاری رکورد `AUTO-RECOVERY-ID`، checkpoint امن، correction، recheck و final status می‌خواهد.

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

`KI-ILS-009` mandatory gate skipped/merged/substituted یا Draft با `PRE-DRAFT-INTEGRITY: FAIL/Unverified` → Draft متاثر را متوقف، exact `GATE-ID` را به آخرین checkpoint verified برگردان، فقط Gate مفقود و descendantهای آن را re-run، integrity را recheck و recovery را disclose کن `REG-ILS-127-*`. recovery دوم یا state/owner بازیابی‌ناپذیر → `AUTO-LOOP: prohibited؛ HUMAN-DECISION: required`.
