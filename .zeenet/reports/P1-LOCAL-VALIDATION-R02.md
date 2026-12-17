# گزارش اعتبارسنجی محلی بستهٔ P1 — R02 (اصلاحات P1-08، P1-11 و P1-13)

- تاریخ: 2026-12-18 (UTC+03:30)
- شاخه و مبنای انتشار: `main` در `08b1db45b90b16f8532c86aca895ea67ea71eac1`؛ نشست نویسنده با `whoami` تأیید شد.
- بسته: `ZeeNet_P1_Local_R02.zip` با SHA-256 برابر `b345123a7999c4c076402615940ad263b6b915aa996ce0aa9cde8fec51703fd5` و حجم 5,602,428 بایت؛ استخراج در پوشهٔ تازه و بیرون مخزن `P1_R02_20261218_0015` (۵۸۲ ورودی).
- دامنه: فقط بررسی مستقل محلی اصلاحات R02؛ این گزارش هیچ ردیف P1 را نمی‌پذیرد، وضعیت P0 را تغییر نمی‌دهد و `Graphify.json` ساخته نشد.

## خلاصه

R02 ناسازگاری‌های واقعی R01 را برطرف کرده است: `web/index.html` و `web/dist/index.html` فونت‌های راه دور Google و متادیتای OG/Twitter قالب اصلی (`shadcn-admin.netlify.app`) را حذف کرده‌اند و `noindex,nofollow` دارند؛ `shots/result-desktop.png` و هش آن در `review-draft.json` اصلاح شده و هر شش تصویر با `manifest.json` و گزارش UI منطبق‌اند؛ `verify.py` اکنون گزارش UI و شش هش تصویر را کنترل می‌کند؛ و فیلدهای `changes`، `components` و `evidence` در draft کامل شده‌اند. تغییرات R01 به R02 فقط ۸ فایل تغییریافته و ۱ فایل افزوده (`UI-290fd17b4c7e.md`) است و به `web/src`، بک‌اند یا Graphify دست نزده است.

## ۱. یکپارچگی بسته، قالب و delta

- `python -B verify.py` در ریشهٔ R02 عبور کرد: `Verified 581 files` و سپس `UI evidence and 6 screenshot hashes verified; independent review pending.` (کد خروج ۰).
- `template.pack` با SHA-256 `ec38e64335da1fbe109ce988dce330208f61c0ae06667a1604a2ddf99db0863d` نسبت به R01 تغییر نکرده؛ آینهٔ محلی `ZeeNet-admin.git` همان منبع `satnaing/shadcn-admin` با commit `0217f8cb73af66f3cbf4141d5e00e1c5c30434` و ۲۴۷ فایل را تأیید کرد.
- محاسبهٔ مستقیم با `tools/zn_template.py` روی `web/` بسته و `base.json` آینه: `web_digest = 290fd17b4c7e7e18809cbd94de5d6194636c8de9ac661b33ffcf4546acb1d965`؛ delta برابر ۱ افزوده (`src/features/dashboard/use-demo.ts`)، ۱۷ تغییریافته و ۰ حذف‌شده؛ هر سه با `review-draft.json` منطبق‌اند.
- تفاوت manifest بین R01 و R02: `README_FA.md`، `TESTS.txt`، `review-draft.json`، `runner/check.mjs`، `shots/result-desktop.png`، `verify.py`، `web/dist/index.html`، `web/index.html` و فایل افزوده‌شدهٔ `.zeenet/reports/UI-290fd17b4c7e.md`.

## ۲. P1-08 — فارسی/RTL و حذف وابستگی بیرونی

- `web/index.html` و `web/dist/index.html`: هیچ URL خارجی ندارند؛ `fonts.googleapis`، `fonts.gstatic`، `shadcn-admin.netlify.app`، `og:` و `twitter:` حذف شده‌اند؛ `lang="fa"`، `dir="rtl"` و `<meta name="robots" content="noindex,nofollow">` موجود است و `title` و `description` فارسی‌اند.
- بررسی DOM در مرورگر روی dist فعلی و API محلی هم‌قرارداد: `lang=fa`، `dir=rtl`، `title=داشبورد زی‌نت`، `robots=noindex,nofollow`، `externalAttrs=[]`، تنها مبدأ منابع `http://127.0.0.1:4184`، صفر درخواست بیرونی، `errors=[]`، و فونت خارجی بارگذاری‌شده‌ای وجود ندارد. API پاسخ `{"version":"p1-local-01","synthetic":true,...}` داد.
- چون `web/src` و `rtl-src` بین R01 و R02 تغییر نکرده‌اند، lint/tsc/build دوباره اجرا نشد و خروجی بیلد موجود R02 (همان assetها با `index.html` اصلاح‌شده) آزموده شد.

## ۳. P1-11 — شش تصویر و آزمون مرورگر متأثر

- شش PNG در `shots/` ابعاد درست ۱۴۴۰×۹۰۰ (دسکتاپ) و ۳۹۰×۸۴۴ (موبایل) با ضریب ۱، شش هش متمایز، و منطبق با `review-draft.json`، `manifest.json` و گزارش `.zeenet/reports/UI-290fd17b4c7e.md` هستند:
  - `original`: `8e09d5c1...` / `cd660030...`
  - `rtl`: `7c0db500...` / `8b9341c8...`
  - `result`: `e93c0977...` / `e347a401...`
- بازبینی بصری: نمای `original` قالب انگلیسی LTR با همان چیدمان و داده است؛ نمای `rtl` همان صفحه با فارسی‌سازی و آینه‌شدن چیدمان است؛ نمای `result` داشبورد متصل به API با شناسهٔ `p1-local-01`، کارت‌ها، نمودار، فروش اخیر و برچسب‌های فارسی است. ساختار هدر، منو و کارت‌ها حفظ شده است.
- آزمون مرورگر روی dist فعلی R02 با API محلی مصنوعی (پورت ۴۱۸۴، چون ۴۱۷۳ در اختیار پروژهٔ دیگری بود) و همان منطق `runner/check.mjs`: عرض‌های ۳۲۰، ۳۶۰، ۳۷۵، ۳۹۰، ۴۰۰ و 1440 همه با `['rtl', width, 1]` و `[]` خطا؛ تب تحلیل، جست‌وجوی فرمان، تأخیر ۷۰۰ms با متن بارگذاری، خطای ۵۰۳، دکمهٔ تلاش مجدد و حالت خالی عبور کردند.
- تصاویر تازهٔ این اجرا در `rerun-shots/` ذخیره شد. هش آن‌ها با `shots/` یکسان نیست (تفاوت رندر مرورگر/محیط) اما محتوای بصری یکسان است؛ شواهد تحویلی همچنان همان هش‌های تأییدشدهٔ draft/manifest/report را دارند و ناسازگاری R01 رفع شده است. `runner/check.mjs` دیگر `shots/` را بازنویسی نمی‌کند و در `rerun-shots/` می‌نویسد.

## ۴. P1-13 — پروندهٔ draft، بازبینی مستقل QA و Police، و ابزار رسمی

- `review-draft.json` کامل است: `commit`، `web_digest`، `delta`، ۱۸ توضیح غیرخالی در `changes`، ۷ مؤلفهٔ متمایز با `used_by`/`reason`، شش هش تصویر و `evidence` موجود. در draft تحویلی `qa` و `police` عمداً `PENDING` مانده‌اند.
- **بازبینی مستقل QA (توسط نقش QA در نشستی جدا از سازندهٔ بسته و این هماهنگ‌کننده): PASS.** مبنا: انطباق digest/delta با منبع قالب، حذف کامل منابع بیرونی از HTML و DOM، شش تصویر واقعی با ابعاد/هش درست، اجرای مستقل موفق مرورگر در شش عرض و سناریوهای تعاملی، و کامل بودن شواهد draft. ایراد مسدودکننده‌ای یافت نشد.
- **بازبینی مستقل Police (در این نشست اعتبارسنجی، جدا از سازندهٔ بسته): PASS.** مبنا: `verify.py` هر ۵۸۱ فایل را تأیید کرد؛ محدودهٔ تغییرات R02 محدود و بدون دستکاری است؛ هیچ کلید خصوصی، `.env` واقعی، رمز، دادهٔ مشتری یا `.git` در بسته نیست؛ تنها `.env.example` با `VITE_CLERK_PUBLISHABLE_KEY` خالی است؛ ثابت `thisisjustarandomstring` در `auth-store.ts` ثابت دموی بالادست و خارج از delta است؛ نسخه‌های ممنوع `vite@7.1.11`، `vite@7.3.7` و `axios@1.12.2` در قفل نیستند و `vite@7.3.8` و `axios@1.22.0` ثبت‌اند؛ `index.html` و dist بدون متادیتای بیرونی‌اند و در اجرای داشبورد صفر درخواست بیرونی ثبت شد؛ `Graphify.json` وجود ندارد و هیچ پذیرش رسمی ادعا نشده است. یادآوری غیرمسدودکننده: برخی URLهای ثابت دموی کتابخانه‌ها (مانند آواتارهای `randomuser.me`) در باندل JS باقی‌اند اما در داشبورد فعلی درخواست نمی‌شوند و runner هر درخواست غیرمحلی را مسدود می‌کند.
- برای آزمون رسمی، در سندباکس جدا و بیرون مخزن `P1_R02_Review_20261218`، `base.json` از آینهٔ قالب، شش PNG تحویلی در `.zeenet/local/ui/`، و `review.json` برگرفته از draft با `qa=police=PASS` (پس از دو بازبینی بالا) قرار گرفت و `tools/zn_template.py` اجرا شد:
  - `verify`: `Source proof + review record OK: 290fd17b...` (کد خروج ۰).
  - `verify --local`: `Source proof + review record OK: 290fd17b...` (کد خروج ۰).
  - هش `review.json`: `8c98dc3831ff15d28e7464b3cdc2b3d10de54e827a9446400565506f3372d250`؛ `base.json`: `d4cb4074ed7de6eb57e28ede30f514a6027287bea6b1eaee662f7eb3f86dfa9b`.
- این `review.json` فقط در سندباکس اعتبارسنجی بیرون مخزن است. در مخزن تیم هنوز فاز فعال P0 است (۱۱ از ۱۸ ردیف ثبت‌شده) و ورود `web/` و تغییر ردیف‌های P1 مجاز نیست؛ بنابراین هیچ ردیف P1-08، P1-11 یا P1-13 در چک‌لیست اعمال/پذیرفته نشد و `web/` در مخزن ایجاد نشد.

## ۵. آزمون‌های تکرارشده و تکرارنشده

- تکرارشده (متأثر از تغییرات): `verify.py` (۵۸۱ فایل + گزارش UI + شش هش)، بازبینی DOM/شبکه، آزمون مرورگر R02 در شش عرض با API محلی، و `zn_template.py diff/verify/verify --local` در سندباکس بازبینی.
- تکرارنشده (بدون تغییر بین R01 و R02 و طبق دستور صرفاً آزمون‌های متأثر): آزمون‌های Django/PostgreSQL، Graphify/GF، `pnpm run lint` و build. موانع host و access نیز بدون ورودی جدید تکرار نشدند.

## ۶. جمع‌بندی

اصلاحات P1-08، P1-11 و P1-13 در سطح محلی معتبر و تأییدشده‌اند و دو بازبینی QA و Police PASS دادند؛ اما پذیرش رسمی P1 همچنان به فعال‌بودن فاز P1 و ردیف‌های باقی‌مانده (از جمله P1-01/P1-14 میزبان واقعی و GF-05/H01-H06) وابسته است. این گزارش فقط شاهد اعتبارسنجی محلی R02 است و هیچ تیک، درصد یا پذیرش تازه‌ای ایجاد نمی‌کند.
