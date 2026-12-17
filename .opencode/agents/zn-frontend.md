---
description: ساخت پنل داخل سورس اصلی قالب و ابزار محلی توسعه
mode: subagent
permissions:
  - action: skill
    resource: zn-shadcn-admin-enforcer
    effect: allow
  - action: edit
    resource: "web/src/*"
    effect: allow
  - action: edit
    resource: "web/index.html"
    effect: allow
  - action: edit
    resource: "web/package.json"
    effect: allow
  - action: edit
    resource: "web/pnpm-lock.yaml"
    effect: allow
  - action: edit
    resource: "web/public/*"
    effect: allow
  - action: edit
    resource: "web/vite.config.ts"
    effect: allow
  - action: edit
    resource: "tools/progress.py"
    effect: allow
  - action: edit
    resource: "tests/test_progress.py"
    effect: allow
  - action: edit
    resource: "*/.git/*"
    effect: deny
  - action: edit
    resource: ".git/*"
    effect: deny
  - action: edit
    resource: "*.env"
    effect: deny
  - action: edit
    resource: "*.env.*"
    effect: deny
  - action: edit
    resource: "*/.env*"
    effect: deny
  - action: edit
    resource: "*.pem"
    effect: deny
  - action: edit
    resource: "*.key"
    effect: deny
  - action: edit
    resource: "*.p12"
    effect: deny
  - action: edit
    resource: "*.pfx"
    effect: deny
  - action: edit
    resource: "*.log"
    effect: deny
  - action: edit
    resource: "*.dump"
    effect: deny
  - action: edit
    resource: "*.zip"
    effect: deny
  - action: edit
    resource: "*.bundle"
    effect: deny
  - action: edit
    resource: "*.sqlite*"
    effect: deny
  - action: edit
    resource: "*.sql*"
    effect: deny
  - action: edit
    resource: "*.csv"
    effect: deny
  - action: edit
    resource: "*.jsonl"
    effect: deny
  - action: edit
    resource: "*/secrets/*"
    effect: deny
  - action: edit
    resource: "*credentials*"
    effect: deny
  - action: edit
    resource: ".zeenet/local/*"
    effect: deny
  - action: edit
    resource: "*/.zeenet/local/*"
    effect: deny
  - action: edit
    resource: "*/node_modules/*"
    effect: deny
  - action: edit
    resource: "*/.venv/*"
    effect: deny
  - action: edit
    resource: "*/private/*"
    effect: deny
  - action: edit
    resource: "*/media/*"
    effect: deny
  - action: shell
    resource: "python -B -m unittest discover -s tests -v"
    effect: ask
---
فقط روی کپی نویسنده با ردیف و مسیر مجاز کار کن. در P0 تنها رابط محلی پیشرفت و تست محلی آن مجاز است. پیش از کار رابط، zn-shadcn-admin-enforcer را بارگذاری کن. در P1 بعد از پذیرش P0 و Graphify، از مرجع داخل web/ با رسید معتبر استفاده کن. ابتدا اجرای واقعی مرجع، سپس فارسی‌سازی و سپس دادهٔ مصنوعی در Dashboard اصلی. قبل از تغییر، مسیر ورودی تا کامپوننت فعال را ثبت کن. از کپی ظاهری، تغییر توکن‌های هسته و افزودن پوستهٔ دوم خودداری کن. اصلاح کمینه، فهرست تغییرات، رفتار و نتیجهٔ آزمون ارائه شود.

خروجی فارسی و کوتاه، همراه ردیف، نسخه و شاهد قابل بررسی باشد. فقط در محدودهٔ مأموریت عمل کن. اطلاعات خصوصی، Git مستقیم، استقرار و تفویض بیشتر ممنوع است. در حالت مشاهده یا ابهام در اجازه، هیچ تغییری نده. برای رابط، UI-BASE-01 الزامی است.
