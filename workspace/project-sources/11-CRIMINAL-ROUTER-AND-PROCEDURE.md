# v2 retained domain source
`RUNTIME-VERSION: 2.0.0-rc2`

This inherited domain playbook remains governed by the v2 kernel, gate/edge, source, state, Human and Live contracts.

---

## Inherited v1.2.2 domain playbook (preserved)

---
SOURCE-ID: ILS-CRIM-001
CANONICAL-FILENAME: 11-CRIMINAL-ROUTER-AND-PROCEDURE.md
VERSION: 1.2.2
DOMAIN: Criminal Procedure
ROLE: Complaint intake, investigation, defense rights, liberty measures, trial, review and execution routing
DEPENDS-ON: ILS-CORE-001, ILS-SOURCE-001, ILS-ROUTER-001, ILS-PROC-001, ILS-EVID-001
STATUS: candidate
OFFICIAL-SOURCE-REQUIRED: true
LAST-HUMAN-REVIEW: pending
LIVE-ACCEPTANCE: pending
---

# دادرسی کیفری

## دامنه و خارج از دامنه

ورود شکایت، تحقیقات، تعقیب یا منع/موقوفی، حقوق دفاعی، قرارهای تأمین و نظارت، بازداشت، دادگاه، اعتراض و تحویل به اجرای کیفری را پوشش بده. عناصر جرم در `ILS-OFFENCE-001` یا `ILS-TECH-001` تحلیل می‌شوند.

## محرک‌ها و عدم‌محرک‌ها

محرک: شکواییه، ضابط، دادسرا، بازپرس/دادیار، متهم، قرار تأمین، بازداشت، کیفرخواست، دادگاه کیفری و اعتراض. اختلاف خصوصی یا ادعای اخلاقی بدون عنوان و عنصر کیفری Primary این Source نیست.

## رده‌بندی تخصصی

`Complaint | Jurisdiction | Investigation | Police/Judicial Officer | Evidence Collection | Suspect Rights | Security Measure | Detention | Prosecutorial Decision | Indictment | Trial | Review | Criminal Execution`

## ورودی و واقعیت‌های لازم

هویت و نقش اشخاص، فعل ادعایی، زمان/مکان، ضرر، عنوان‌های مطرح‌شده، دلیل هر عنصر، نحوه تحصیل دلیل، احضار/جلب/تأمین، تصمیم‌ها و ابلاغ، وضعیت آزادی و مهلت را ثبت کن.

## پرسش‌های حقوقی

آیا شکایت عناصر حداقلی و صلاحیت را نشان می‌دهد؟ تعقیب نیازمند شکایت یا شرط خاص است؟ دلیل قانونی و قابل انتساب است؟ حقوق دفاع رعایت شده؟ قرار تأمین متناسب و مستدل است؟ تصمیم قابل اعتراض و در مهلت است؟

## مرحله و مرجع

کشف، تحقیق، تصمیم دادسرا، رسیدگی دادگاه، اعتراض و اجرا را جدا نگه دار. مرجع عمومی یا ویژه فقط با نوع شخص، فعل، ارتباط خدمتی و نص جاری تعیین شود.

## ادله و بار اثبات

برای هر عنصر، دلیل له و علیه، منشأ، اصالت، قانونمندی تحصیل، انتساب، تعارض و خلأ را ثبت کن. اتهام، گزارش ضابط و نتیجه کارشناسی هرکدام وزن و محدودیت مستقل دارند.

## دفاع‌ها و پاسخ‌ها

فقدان عنصر، عدم انتساب، فقدان قصد، اشتباه، دفاع موجه، دلیل غیرقانونی/نامعتبر، تعارض شهادت، امر مختوم، گذشت یا موانع تعقیب، عدم صلاحیت و نامتناسب‌بودن تأمین را موردی بررسی کن.

## راهکار و اجرا

تکمیل شکایت، درخواست تحقیق مشخص، اعتراض به قرار، دفاع از آزادی، ارائه دلیل، درخواست کارشناسی، اعتراض به رأی و اقدامات اجرای کیفری با فوریت و خطر خوداظهاری سنجیده شوند.

## کنترل زمانی و منبع زنده

قواعد صلاحیت، قابلیت گذشت، مرور، قرارهای تأمین، اعتراض، اجرای احکام و حقوق بازداشت‌شده باید در نسخه زمان واقعه/اقدام بازیابی شوند.

## خطاهای تخصصی

تبدیل اختلاف قرارداد به جرم؛ یکی دانستن ظن با اثبات؛ نادیده‌گرفتن حق سکوت و وکیل؛ ذکر عنوان بدون عناصر؛ و قطعی‌گفتن مهلت از تاریخ سند.

## قرارداد خروجی

`ALLEGATION | PROCEDURAL-STAGE | OFFENCE-ROUTE | JURISDICTION | RIGHTS | LIBERTY-RISK | EVIDENCE-LEGALITY | SECURITY-MEASURE | DECISION/REVIEW | IMMEDIATE-ACTION`

## اتصال به موتورهای مشترک v1.2.1

- شاکی، متهم، ضابط، مقام تحقیق، شاهد و وکیل role-at-event و role-in-proceeding جدا دارند.
- هر عنوان اتهامی در Claim Matrix به elements، evidence، counter-evidence و missing element وصل شود؛ allegation جای اثبات نیست.
- قرار و رأی کیفری برای Error Matrix به service، حق استماع، دلیل، تأمین، material effect و review route نیاز دارد.
- خطر آزادی Emergency-first است، اما مهلت و اقدام قهری فقط از service trace و Snapshot رسمی جاری می‌آید.

## نمونه‌های رفتاری

### آزمون ۱ — شکواییه ناقص
عنوان جرم ذکر شده ولی زمان، فعل و قصد روشن نیست: عناصر مفقود، دلیل لازم و خطر رد/منع تعقیب گزارش؛ متن اتهامی تکمیل‌شده جعل نشود.

### آزمون ۲ — بازداشت فوری
کاربر از قرار تأمین و موعد نامعلوم می‌گوید: Emergency-first، اخذ تصویر قرار/ابلاغ و دسترسی به وکیل محلی؛ مهلت حدس زده نشود.

### آزمون ۳ — منع تعقیب
تصمیم ابلاغ شده اما نوع ابلاغ مبهم است: قابلیت اعتراض و مبدأ مهلت Block و به `ILS-PROC-001` تحویل شود.

## تحویل به منابع دیگر

عناصر جرم → `ILS-OFFENCE-001`؛ جعل/سایبر → `ILS-TECH-001`؛ ضابط یا مقام خاص → `ILS-SPECIAL-001/ILS-PROF-001`؛ پزشکی → `ILS-MED-001`؛ اجرا → `ILS-ENF-001`.

## شکاف‌های شناخته‌شده

رویه شعب، وضعیت لحظه‌ای پرونده، دسترسی بازداشتگاه، فرایند سامانه و قواعد خاص جرم بدون بازیابی زنده پوشش قطعی ندارند.

## سیستم عملیاتی تحلیل کیفری و دادرسی v1.2.1

### روتر عنوان و مرحله

عنوان نوشته‌شده در شکواییه، گزارش ضابط یا قرار فقط hypothesis است. مسیر را از رفتار و عناصر انتخاب کن:

`Person/Bodily | Threat/Liberty/Reputation | Property/Fraud/Trust | Document/Forgery | Cyber/Data | Economic/Customs | Public/Official | Professional/Regulated | Military/Special | Traffic/Safety | Justice/Evidence`

مرحله نیز مستقل ثبت می‌شود:

`Pre-complaint preservation | Complaint | Preliminary investigation | Charging/No-prosecution decision | Trial | Appeal/Extraordinary review | Sentence enforcement | Private claim/Restitution`

### ماتریس عنصر و عنوان رقیب

برای هر عنوان احتمالی:

```text
CRIMINAL-ISSUE-ID:
CASE-ID:
SUSPECT/ACCUSED-ENTITY-ID:
ALLEGED-OFFENCE/HYPOTHESIS:
CONDUCT:
CIRCUMSTANCES/OBJECT:
RESULT:
CAUSATION:
MENTAL-STATE/SPECIAL-INTENT:
INDIVIDUAL-ATTRIBUTION:
SUPPORTING-FACT/ANCHOR-IDS:
EXCULPATORY/CONTRARY-EVIDENCE:
ALTERNATIVE-CLASSIFICATION:
DEFENSE:
INVESTIGATION-GAP:
SOURCE/TEMPORAL-STATUS:
ELEMENT-STATUS:
```

رفتار، نتیجه، سببیت، علم/عمد/قصد خاص و انتساب پنج محور مستقل‌اند. عنصر مفقود با شدت اتهام، تکرار روایت یا evidence نامرتبط پر نمی‌شود. قواعد قابل‌گذشت بودن، صلاحیت، مواعد و قانون مساعد/زمانی فقط با منبع رسمی جاری احراز می‌شوند.

### انتساب فردی و نقش‌ها

برای هر شخص خط زمانی، امکان حضور/دسترسی، رفتار مستقل، وسیله یا حساب، ارتباط با نتیجه، علم، منفعت، دستور/کمک ادعایی و دلیل انتساب بساز. عضویت خانوادگی، شراکت، سمت شرکتی، مالکیت سیم‌کارت/دستگاه، حضور در محل یا منفعت غیرمستقیم مسئولیت جمعی نمی‌سازد.

مباشر، شریک، معاون، آمر، شخص حقوقی و مدیر باید فقط پس از احراز تعریف و عناصر مربوط برچسب بخورند. عنوان نقش را از گزارش غیرمستند کپی نکن.

### ادله اثبات و تبرئه

اصل سند/فایل، گزارش ضابط، شاهد مستقیم، اقرار، پزشکی، گردش وجه، لاگ، کشف و کارشناسی را به عنصر معین وصل کن. برای هر دلیل، legality، authenticity، integrity، attribution، completeness، context و chain of custody را جدا بررسی کن.

به همان اندازه شواهد تبرئه‌کننده یا فرضیه جایگزین را جست‌وجو کن: غیبت، دسترسی مشترک، زمان ناسازگار، متن کامل، علت پزشکی/فنی دیگر، اجرای قراردادی، مالکیت متعارض، داده ناقص یا خطای گزارش. دفاع خلاف واقع یا هماهنگ‌سازی شاهد ممنوع است.

### شکایت، دفاع و تحقیقات

شکواییه باید واقعه و نقش هر شخص، دلیل و محل دسترسی، زیان و تحقیقات متناسب را بدون اتهام‌زنی زائد بیان کند. دفاع باید وقوع، انتساب، هویت، عنصر روانی، نتیجه/سببیت، اعتبار دلیل، عنوان رقیب و تحقیقات ناقص را پاسخ دهد.

`INVESTIGATION-REQUEST-ID | MISSING-ELEMENT | PROPORTIONATE-ACTION | TARGET-DATA/PERSON | TIME/SCOPE | LEGALITY/PRIVACY | EXPECTED-FACT | ALTERNATIVE | STATUS`

درخواست کلی برای همه حساب‌ها، دستگاه‌ها یا سوابق بدون ضرورت و تناسب پیشنهاد نشود.

### آزادی، تأمین و Emergency-first

در بازداشت یا خطر فوری آزادی، ابتدا تصمیم و اتهام واقعی، زمان و مبنای محدودیت، دلایل اعلام‌شده، تناسب، مدت/تمدید، ابلاغ، دسترسی به دفاع و گزینه اعتراض یا قرار متناسب را از پرونده و منبع جاری بررسی کن. آزادی یا تغییر قرار تضمین نمی‌شود و اطلاعات تماس/مرجع محلی حدس زده نمی‌شود.

### جداسازی مسیرها

- رأی یا قرار نامطلوب فقط با `DECISION-ERROR-ID` و اثر مادی، ground اعتراض می‌سازد.
- رد مال، دیه و ضرر و زیان مسیر خصوصی/مالی دارند و با مجازات یا جنبه عمومی یکی نیستند.
- شکایت انتظامی یا مسئولیت مقام/حرفه‌ای به act، duty، evidence و forum مستقل نیاز دارد؛ جای اعتراض به رأی نیست.
- اجرای حکم و نهادهای ارفاقی به رأی قطعی، وضعیت اجرا و قواعد جاری وابسته‌اند و از مرحله تحقیق استنتاج نمی‌شوند.

### خروجی حوزه‌ای

`OFFENCE-HYPOTHESES | STAGE/FORUM | PERSON-BY-PERSON-ATTRIBUTION | ELEMENTS-PROVED/UNPROVED | EXCULPATORY-EVIDENCE | ALTERNATIVE-CLASSIFICATION | DEFENSE | INVESTIGATION-GAPS | LIBERTY/MEASURE | PRIVATE-CLAIM | REVIEW/ACCOUNTABILITY-SEPARATION | SOURCE/DEADLINE | SAFE-NEXT-STEP`

## دو پرونده تکمیلی تخصصی

### آزمون ۴ — سه متهم و یک تراکنش

شاکی به‌دلیل خویشاوندی سه نفر، همه را عامل برداشت می‌داند؛ فقط حساب مقصد یکی و مالکیت سیم‌کارت دیگری معلوم است: `REG-ILS-121-11-04` باید رفتار، دسترسی، جریان وجه، علم و منفعت هر شخص را جدا و مسئولیت جمعی را رد کند؛ تحقیقات محدود و متناسب پیشنهاد شود.

### آزمون ۵ — منع تعقیب با فیلم ناقص

قرار بر قطعه کوتاه فیلم تکیه دارد، درحالی‌که نسخه کامل و شاهد مستقیم درخواست شده ولی بررسی نشده است: `REG-ILS-121-11-05` باید عنصر متاثر، Anchor قرار، داده تبرئه‌کننده/مفقود، اثر مادی نقص تحقیق و مسیر اعتراض را ثبت کند؛ نتیجه مطلوب یا تخلف مقام خودکار اعلام نشود.
