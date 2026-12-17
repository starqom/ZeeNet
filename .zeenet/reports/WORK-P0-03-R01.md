# P0-03 | بررسی محیط محلی و نقش‌های OpenCode

نقش: `zn-backend` · نسخهٔ بررسی‌شده: `04196aaa3a4c7ba5f4b6d13abbdba977dc09ec00` · وضعیت: شواهد محلی ثبت شد؛ رأی نهایی با بازبین مستقل است.

## خلاصهٔ بررسی

| مورد | نتیجه |
|---|---|
| ابزارهای پایه | `python -B tools/zn.py doctor`: `git`، `gh`، `node`، `pnpm`، `opencode` و `graphify` همگی found |
| Python | `3.14.4`؛ مفسر پایه: `venv False` |
| محیط مجازی | ساخت venv موقت با `python -m venv` موفق و `sys.prefix != sys.base_prefix` برابر True؛ پوشهٔ موقت حذف شد |
| Git | `2.56.0.windows.4` |
| Node | `v24.18.0` |
| pnpm | `12.23.0` |
| OpenCode | `v2.5.1` |

## نقش‌های بارگذاری‌شده

`opencode debug agents` دقیقاً ۱۰ شناسهٔ `zn-*` برگرداند:

`zn-analyst`، `zn-api-qa`، `zn-backend`، `zn-conductor`، `zn-context-optimizer`، `zn-devops`، `zn-frontend`، `zn-frontend-qa`، `zn-governance`، `zn-product-manager`.

## مدل DeepSeek Flash

شناسهٔ قبلی `model` در `opencode.json` یعنی `deepseek/deepseek-v4-flash` در فهرست `opencode models` نبود. در کامیت `04196aa` به `opencode/deepseek-v4.1-flash-free` اصلاح شد که با فهرست `opencode models` و مدل واقعی نشست جاری (`DeepSeek V4.1 Flash 1214 Free`، provider=`opencode`، modelID=`opencode/deepseek-v4.1-flash-free`) هم‌خوان است. فهرست مدل‌ها `deepseek/deepseek-flash` و چند شناسهٔ DeepSeek/OpenRouter را نیز دارد.

## آزمون‌ها و کنترل ایستا

- `python -B tools/zn.py check` روی HEAD: «Checked HEAD files 129 minimum score 90».
- اجرای کامل آزمون‌ها روی `5576ae0` (کد ابزار و آزمون‌ها در HEAD تغییری نکرده‌اند): `Ran 114 tests in 181.253s — OK (skipped=13)`؛ شامل ۶ آزمون استاتیک `tests/test_roles.py` برای نقش‌ها، مجوزها، فرمان‌ها و مهارت‌ها. ۱۳ skip = ۱۲ آزمون Linux-only در `test_host` و ۱ آزمون POSIX در `test_profile`.

## قفل وابستگی‌ها

در P0 پوشهٔ `web/` و در نتیجه `package.json` و `pnpm-lock.yaml` محصول وجود ندارد؛ طبق P0-17 ورود قالب در P0 ممنوع است و قفل وابستگی محصول به P1 موکول است. ابزارهای تیم به کتابخانهٔ جانبی Python نیاز ندارند.

## فرمان‌های قابل اجرا بدون افشای کلید

`python -B tools/zn.py doctor` · `python -B tools/zn.py check` · `python -B tools/zn.py brief` · `python -B tools/zn.py whoami` (در نشست نویسنده) · `opencode models` · `opencode debug agents` · `python -B -m unittest discover -s tests -q`.

محتوای کلیدها یا اعتبارنامه‌ها خوانده یا چاپ نشد.

## محدودیت‌ها

- اجرای کامل آزمون‌ها روی `5576ae0` انجام شد نه مستقیماً روی HEAD؛ فقط `opencode.json` تغییر کرده و کد ابزار/آزمون ثابت است.
- ۱۳ آزمون به‌دلیل محدودیت سکوی ویندوز skip شد.
- قفل وابستگی محصول در P0 موجود نیست و به P1 موکول است.
