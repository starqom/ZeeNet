# گزارش اعتبارسنجی محلی بسته P1 — R01

- تاریخ: 2026-12-17 (UTC)
- شاخه مرجع: `main` در `8aa8029cc528e930c03f77b748aa82b076f9cea4`
- نشست: writer تأییدشده (`whoami` موفق) پیش از انتشار این گزارش
- بسته: `P1_Local_20261217_2115` با SHA-256 برابر `074d14f7f0d5b77f492ed8b4c0551d4fdb42914d455ac729f5b7666bc575093c`
- دامنه: فقط آزمون‌های مستقل محلی P1؛ این گزارش هیچ ردیف P1 را نمی‌پذیرد و وضعیت P0 را تغییر نمی‌دهد.

## خلاصه

بسته P1 از نظر یکپارچگی فایل‌ها، قالب پایه، ساخت و lint فرانت‌اند، آزمون‌های Django، اتصال واقعی به PostgreSQL، APIهای health/dashboard، رفتار مرورگر در شش عرض، و بخشی از Graphify محلی با موفقیت آزمون شد. با این حال پذیرش P1 ممکن نیست: شواهد میزبان برای P1-01 و P1-14 وجود ندارد، GF-05 و H01-H06 نیازمند عضو دوم و بنچمارک واقعی توکن هستند، و `review-draft.json` دارای چند ناسازگاری واقعی است (از جمله هش تصویر `result-desktop.png` و ارجاع به گزارش غایب).

## ۱. یکپارچگی بسته و قالب

- `python -B verify.py` عبور کرد: ۵۸۰ فایل مطابق `manifest.json`.
- `python -B verify.py ..\ZeeNet-admin.git` مخزن bare قالب را بازسازی کرد و `tools/zn_template.py inspect` تأیید کرد منبع `satnaing/shadcn-admin` در commit `0217f8cb73af66f3cbf4141d5e00e1c5c30434` با ۲۴۷ فایل است.
- `tools/zn_template.py` نسخه‌های وابستگی‌های `web/package.json` را پذیرفت و `LICENSE` اصلی بدون تغییر بود.

## ۲. Graphify (نصب ایزوله و آزمون‌های محلی)

- نسخه هدف `0.9.118`؛ SHA-256 wheel برابر `f572453c275e82dcc052f6cf7fa79c0a5a14eaefab08ac9112e31edf7b9d75aa` و منطبق با `graphify.lock`. مجوز Apache-2.0، سازگاری Python `>=3.11.5,<3.15`.
- نصب آفلاین و hash-locked در `.zeenet/local/graphify/venv` با Python 3.12.16 انجام شد (`--no-index --only-binary=:all: --require-hashes --find-links graphify-wheelhouse`). `pip show graphifyy` نسخه `0.9.118` را تأیید کرد و `graphify --help` کار کرد. wheel در `.zeenet/local/graphify/graphifyy.whl` کپی شد.
- `python -B tools/graph_check.py --fingerprint` مقدار `c60d08c5fcc8ddc82113d1eed674b38ca43eebcd968cd9aa19998a38d328c0b6` را برگرداند.
- آزمون آفلاین/شبیه‌سازی‌شده روی fixture دو فایلی با CLI ایزوله، بدون کلید API، `HOME` ایزوله و پروکسی‌های بسته به پورت مرده:
  - `extract --code-only --no-cluster`: خروجی ۵ node و ۷ edge با انتساب منبع درست (`helper()` در `a.py L1`). (GF-01)
  - `explain b.py`, `path b.py a.py`, و `query helper`: همه با کد خروج ۰ و ارجاع منبع/خط و confidence پاسخ دادند. (GF-02)
  - `extract` دوم: `0 code ... changed; 2 unchanged` و خروجی دست‌نخورده ماند؛ پس از تغییر `b.py` دستور `update` فقط ۱ فایل از ۲ فایل را دوباره استخراج کرد (۶ node و ۹ edge)؛ پس از نشاندن پرچم `needs_update` (شبیه‌سازی تغییر غیرکدی)، `check-update` با کد خروج ۰ نیاز به به‌روزرسانی معنایی را گزارش کرد. (GF-03/GF-04 محلی)
- آزمون واقعی روی کپی `web/src` و `backend` بسته P1 با `--code-only --no-cluster`: ۲۱۷ فایل کد، ۸۶۲ node و ۱۶۵۹ edge با گراف معتبر؛ `explain use-demo.ts` و `query dashboard` موفق بودند.
- **انجام‌نشده/مسدود:** GF-05 و H01-H06 (نیازمند عضو دوم مستقل و اندازه‌گیری واقعی توکن)؛ بنابراین `.zeenet/reports/Graphify.json` ساخته نشد و ردیف‌های P1-02 تا P1-04 قابل پذیرش نیستند.

## ۳. بک‌اند و PostgreSQL

- نصب hash-locked در `.venv` با Python 3.12.16 موفق بود: Django `5.2.20`، DRF `3.18.3`، psycopg `3.3.10`.
- آزمون‌های واحد Django: ۵ آزمون موفق؛ `makemigrations --check --dry-run` بدون drift؛ `manage.py check` بدون مشکل. آزمون‌ها `SimpleTestCase` هستند و اتصال زنده PostgreSQL را پوشش نمی‌دهند، بنابراین جداگانه آزمون زنده انجام شد.
- PostgreSQL 16.2 امبدشده روی loopback اجرا شد و نقش `zeenet` و پایگاه `zeenet_test` ساخته شد؛ `manage.py check --database default` بدون خطا بود.
- سرور زنده Django با `ZN_TARGET=test` و `ZN_VERSION=p1-local-01`:
  - `/api/health/`: کد ۲۰۰، بدنه `{"ok":true,"version":"p1-local-01"}`، هدر `Cache-Control` شامل `no-store`.
  - `/api/dashboard/`: کد ۲۰۰، `synthetic: true`، چهار metric رشته‌ای، هدر `no-store`.
  - بدون `ZN_VERSION`: هر دو مسیر کد ۵۰۳ و بدنه `{"ok":false}`.
  - `POST /api/dashboard/`: کد ۴۰۵.
  - پس از توقف PostgreSQL: `/api/health/` همان ۲۰۰ ماند و `/api/dashboard/` کد ۵۰۳ و `{"ok":false}` را در ۲.۰۷ ثانیه برگرداند.

## ۴. فرانت‌اند و مرورگر

- `pnpm install --frozen-lockfile --ignore-scripts` موفق: ۴۴۰ بسته و سیاست زنجیره تأمین lockfile ۵۶۳/۵۶۳؛ Vite `7.3.8` و Axios `1.22.0`.
- `pnpm run lint` موفق؛ `VITE_ZN_VERSION=p1-local-01 pnpm run build` موفق (tsc -b و Vite) با هشدار دو chunk جاوااسکریپت بزرگ‌تر از ۵۰۰ kB.
- آزمون مرورگر با Edge و `playwright-core 1.66.0` روی dist تازه و API محلی هم‌قرارداد (helper ثابت `127.0.0.1:4183`) با `runner/launch.mjs`:
  - عرض‌های ۳۲۰، ۳۶۰، ۳۷۵، ۳۹۰، ۴۰۰، ۱۴۴۰: همه `dir=rtl`، `scrollWidth == width`، وجود `main`، بدون خطای صفحه.
  - در ۱۴۴۰: تب Analytics، جستجو/command menu، حالت تأخیر ۷۰۰ms و متن بارگذاری، خطای ۵۰۳ و دکمه تلاش مجدد، سپس پاسخ با metric خالی و نمایش حالت خالی.
  - اسکرین‌شات‌های تازه در `p1_browser_out/shots/` تولید شد (۱۴۴۰×۹۰۰ و ۳۹۰×۸۴۴). این آزمون روی API helper محلی بود، نه سرور زنده Django؛ API زنده جداگانه در بخش ۳ تأیید شد.
- `web/index.html` هنوز لینک فونت‌های Google Fonts و متادیتای OG/Twitter اصلی Shadcn Admin (از جمله `shadcn-admin.netlify.app`) را دارد؛ runner درخواست‌های غیر localhost را مسدود کرد. این مورد برای آماده‌سازی P1-11/استقرار باید بررسی شود.

## ۵. تطابق review-draft و یافته‌های باز

- `web_digest` مطابق است: `6d02f456f34ec645f0493edf2adcaee139535633aa040a3323a70e28e39d61a8`.
- `delta` دقیقاً مطابق است: ۱ افزوده (`src/features/dashboard/use-demo.ts`)، ۱۷ تغییریافته، ۰ حذف‌شده.
- ۵ هش از ۶ اسکرین‌شات مطابق‌اند. ناسازگاری واقعی:
  - `shots/result-desktop.png` فعلی: `4f897ca9b3512f22a0c7f147522ad61bd89e2df18cf66f2cb44ec5cea87bb054`
  - مقدار ادعاشده در `review-draft.json`: `5c4bd3e47f16ae3ccefc10a3e0a96ca49adf910f607d4416d7d67dcbc790d26c`
- ارجاع `evidence` در draft یعنی `.zeenet/reports/UI-6d02f456f34e.md` در مخزن وجود ندارد.
- فیلدهای `qa` و `police` برابر `PENDING` هستند؛ `components` و `changes` عملاً خالی‌اند. بنابراین draft یک artefact ناتمام است و P1-13 با آن قابل بستن نیست.

## ۶. نگاشت ردیف‌های P1 (فقط ارزیابی محلی، بدون پذیرش)

| ردیف | نتیجه اعتبارسنجی محلی | نکته |
|---|---|---|
| P1-01 | مسدود | نیازمند اندازه‌گیری واقعی Python/PostgreSQL/Cron/SSL روی میزبان |
| P1-02 | جزئی | آزمون واقعی Graphify محلی موفق؛ GF-05 و `Graphify.json` موجود نیست |
| P1-03 | جزئی | رفتار explain/path/query و cache/invalidation محلی موفق؛ بازبینی نهایی نیازمند گزارش Graphify |
| P1-04 | مسدود | GF-05 و H01-H06 نیازمند عضو دوم و بنچمارک واقعی توکن |
| P1-05 | آزمون محلی موفق | Django/DRF/Postgres زنده و خطای ۵۰۳ کنترل‌شده تأیید شد |
| P1-06 | بررسی محلی | `use-demo.ts` فقط پاسخ `synthetic:true` با نسخه منطبق و ۰ یا ۴ metric را می‌پذیرد |
| P1-07 | آزمون محلی موفق | وابستگی‌ها پذیرفته شد؛ lockfile policy و Vite 7.3.8/Axios 1.22.0 تأیید شد |
| P1-08 | جزئی | delta و LICENSE منطبق؛ متادیتا/فونت خارجی `index.html` باز است |
| P1-09 | آزمون محلی موفق | API و حالت‌های loading/error/retry/empty مرورگر تأیید شد |
| P1-10 | آزمون محلی موفق | build/tsc، dir=rtl، main و عرض بدون سرریز در ۶ عرض |
| P1-11 | جزئی | اسکرین‌شات‌های تازه تولید شد؛ ناسازگاری هش draft باقی است |
| P1-12 | آزمون محلی موفق | Django tests، PG زنده، lint/tsc/build؛ توجه: تست‌های واحد DB را mock می‌کنند |
| P1-13 | ناموفق/نیازمند اصلاح | web_digest و delta درست؛ هش result-desktop، ارجاع غایب و فیلدهای PENDING ناسازگارند |
| P1-14 | مسدود | نیازمند استقرار واقعی میزبان و تأیید health واقعی |

## ۷. موانع باز (تغییر نکرده)

- P0-06 و P0-18: مسدود با دلیل `access` (نیازمند شاهد واقعی دستگاه دوم/دسترسی).
- P0-12 تا P0-16: مسدود با دلیل `host` (مسیر Passenger/LiteSpeed در host پاسخ ۴۰۴ می‌دهد نه ۵۰۳ مورد انتظار؛ گواهی TLS خودامضا است).
- P1-01 و P1-14: نیازمند میزبان واقعی.
- P1-04: GF-05/H01-H06 نیازمند عضو دوم و بنچمارک واقعی.
- یافته‌های `review-draft.json` و `web/index.html` نیازمند اصلاح توسط مالک بسته/بازبینی مستقل هستند.

## ۸. وضعیت چک‌لیست

`python -B tools/zn.py checklist check` عبور کرد. فاز فعال همچنان P0 است و ۱۱ از ۱۸ ردیف P0 ثبت‌شده‌اند؛ P0-06/P0-18 بلاک access و P0-12..P0-16 بلاک host هستند. هیچ ردیف P1 فعال یا پذیرفته نشد و هیچ فایل `Graphify.json` ساخته نشد.
