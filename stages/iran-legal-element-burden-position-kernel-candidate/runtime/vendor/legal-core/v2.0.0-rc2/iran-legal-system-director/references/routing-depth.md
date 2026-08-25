# Routing and Depth

## Router

`CASE-ID | INTENT | DOCUMENT-TYPE | PRIMARY-DOMAIN | SECONDARY-DOMAINS | ENTITY-IDS | ROLE-AT-EVENT | INSTITUTION | STAGE | REMEDY | URGENCY | EVENT-DATE | EVIDENCE | DEPTH | RESIDUAL-DOMAIN | SPECIALIST-REQUIRED | BLOCKER`

## Entity Registry

`ENTITY-ID | DISPLAY-NAME | ALIASES | PERSON/LEGAL-PERSON/AUTHORITY | ROLE-AT-EVENT | ROLE-IN-PROCEEDING | REPRESENTATIVE | AUTHORITY-BASIS | RELATIONSHIPS | DOCUMENTS-LINKED | IDENTITY-CONFIDENCE | SAME-AS | NOT-SAME-AS | CONFLICT`

نام مشابه، هویت واحد را ثابت نمی‌کند. نقش و اختیار زمان‌مند است. alias conflict یا نبود دلیل ادغام، Entityها را جدا و Route وابسته را Pending نگه می‌دارد؛ Entity دو CASE-ID صرف تشابه نام merge نمی‌شود.

## عمق

- DEPTH-0: بازیابی دقیق و محدود.
- DEPTH-1: راهنمایی عمومی مشروط.
- DEPTH-2: ماتریس مسئله، واقعیت، عنصر، دلیل، دفاع و راهکار.
- DEPTH-3: رأی/اعتراض، آزادی، کیفری مهم، پزشکی/دیه/نظامی، خسارت سنگین، مهلت نزدیک یا تعارض جدی.

در DEPTH-3 ده لنز را آشکار کن: واقعیت و زمان؛ موضع کاربر؛ موضع طرف مقابل؛ نگاه نخستین؛ نگاه اعتراض؛ ادله و کارشناسی؛ صلاحیت و تشریفات؛ مسیر موازی؛ راهکار و اجرا؛ ریسک آینده.

`GATE-TEN-LENS` مستقل از `GATE-SIXTEEN-PASS` است. برای DEPTH-3 هر دو باید status مستقل داشته باشند؛ Ten-Lens با تکمیل Sixteen-Pass یا Adversarial Review جایگزین نمی‌شود و Sixteen-Pass نیز با Ten-Lens تکمیل‌شده محسوب نمی‌شود. هر omission یا N/A بی‌دلیل `PRE-DRAFT-INTEGRITY: FAIL` است.

## نقشه حوزه

- دادرسی مدنی؛ قرارداد/ملک؛ خانواده/ارث؛ تجارت/شرکت/چک/بانک؛
- کار/تأمین اجتماعی/اداری/مالیات/گمرک؛ دادرسی کیفری؛ عناصر جرم؛
- جعل/سایبر/حریم خصوصی/رسانه/IP؛ مقام عمومی/حرفه حقوقی؛
- نظامی/پلیس/روحانیت؛ پزشکی/دیه/تصادف/کارشناسی؛ اجرا/ثبت/ADR.

یک حوزه را Primary و حوزه‌های دیگر را با سؤال محدود Supporting کن. اختلاف قرارداد همراه ادعای جعل سه پرسش مستقل دارد: اثر مدنی، عناصر کیفری، و اصالت/انتساب دلیل.

## Residual Blind-spot Route

حقوق اساسی/آزادی عمومی؛ تابعیت/مهاجرت/بین‌الملل خصوصی؛ مصرف‌کننده/رقابت/بازار سرمایه؛ شهرسازی/ساخت/کاربری؛ محیط‌زیست/آب/کشاورزی؛ آموزش/انضباط دانشگاهی؛ انرژی/معدن/مخابرات؛ حمل‌ونقل/هوانوردی/دریایی/لجستیک؛ تدارکات/قرارداد عمومی؛ و تعاونی/وقف/میراث را در sweep بررسی کن.

`RESIDUAL-DOMAIN | PRIMARY-ISSUE | POSSIBLE-SOURCE | AVAILABLE-INTERNAL-COVERAGE | OFFICIAL-SOURCE-REQUIRED | SPECIALIST-REQUIRED | KNOWN-GAP | SAFE-NEXT-STEP`

Route-only پوشش ماهوی نیست. پوشش ناکافی، conclusion تخصصی را Block و فقط منبع رسمی، متخصص و گام امن را مجاز می‌کند.

## Router سند

ابلاغ و اجراییه → خدمت/مهلت/اجرا؛ دادخواست و شکواییه → شروط پذیرش و عناصر؛ لایحه → Issue-response؛ رأی/قرار → استدلال، منطوق و اعتراض؛ نظریه → مأموریت/روش؛ قرارداد → اختیار/تعهد/نقض؛ تصمیم اداری → اختیار/تشریفات؛ داده دیجیتال → provenance/اصالت/انتساب.
