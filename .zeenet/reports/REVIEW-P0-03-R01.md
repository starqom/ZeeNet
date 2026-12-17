# بازبینی مستقل P0-03 | محیط محلی، نقش‌ها و مدل

نقش `zn-api-qa` · نسخه `04196aaa3a4c7ba5f4b6d13abbdba977dc09ec00` · مرجع `WORK-P0-03-R01.md`.

مستقل بررسی شد: `python -B tools/zn.py doctor` (ابزارها found، Python 3.14.4، venv False)، نسخه‌های Git 2.56.0.windows.4، Node v24.18.0، pnpm 12.23.0 و OpenCode v2.5.1؛ همگی با گزارش سازگارند.

`opencode debug agents` دقیقاً ۱۰ شناسهٔ عامل `zn-*` برگرداند؛ فهرست گزارش کامل و مطابق `.opencode/agents/*.md` است (`zn-shadcn-admin-enforcer` فقط منبع مجوز skill است، نه عامل). `opencode/deepseek-v4.1-flash-free` در `opencode models` موجود است و مقدار `model` در `opencode.json` همین شناسه است؛ `deepseek/deepseek-flash` نیز دیده شد. کلیدی خوانده یا نقل نشد.

`web/package.json`، `web/pnpm-lock.yaml` و پوشهٔ `web/` وجود ندارند؛ `zn.py check` روی HEAD «Checked HEAD files 129 minimum score 90» بود. آزمون کامل تکرار نشد؛ diff بین `5576ae0` و HEAD تغییری در `tools/` و `tests/` ندارد، پس نتیجهٔ ثبت‌شدهٔ ۱۱۴ آزمون OK با ۱۳ skip قابل اتکاست. مغایرت مؤثر یا افشای کلیدی یافت نشد؛ محدودیت ثبت‌شدهٔ اجرای آزمون روی `5576ae0` صادقانه و بی‌اثر بر شواهد HEAD است.

PASS P0-03
