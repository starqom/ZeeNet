# امکان‌سنجی مستقل FastAPI/ASGI و Redis — R01

## خلاصه

- همگام‌سازی رسمی انجام شد: `main` محلی و `origin/main` هر دو روی `3b90c7004778ffcf7ab54e312ba7ba546c9f42bb` هستند و درخت کار تمیز است. نشست نویسنده با `whoami` برابر `writer-90d5da4e92` تأیید شد.
- آزمون واقعی روی هاست **تکمیل نشد**: این نشست دسترسی Terminal/پنل میزبان و پروفایل خصوصی محلی (`.env`) ندارد. تمام نیازمندی‌ها و دستورات یک‌جا در همین گزارش آمده است.
- یافتهٔ واقعی و مهم TLS: گواهی HTTPS دامنهٔ `app.zeenet.ir` **خودامضا و نامعتبر** است (SSLLabs خارجی: `grade=T`، `gradeTrustIgnored=A`). این مورد `wire.healthy` و هر تست HTTPS با اعتبارسنجی فعال را مسدود می‌کند.
- پاسخ زندهٔ برنامهٔ P0 همچنان `503` با بدنهٔ `{"ok":false}` است که دقیقاً رفتار عمدی پیش از اولین استقرار در `passenger_wsgi.py` است.
- Mirror میزبان فقط مخازن OS/EPEL را ارائه می‌دهد (EPEL10 بسته‌های FastAPI/Uvicorn/a2wsgi/Redis را دارد؛ EPEL9 فاقد FastAPI/Uvicorn است) و PyPI index ندارد؛ راه‌حل قابل حمل برای venv، Wheelhouse آفلاین است.
- اعتبارسنجی محلی بیرون مخزن: FastAPI + a2wsgi + uvicorn و اسکریپت Redis (با سرور Mock RESP، نه Redis واقعی) با موفقیت آزموده شدند؛ Wheelhouse برای Python 3.10 تا 3.13 (manylinux2014_x86_64) ساخته شد.
- هیچ کد محصول، قانون، چک‌لیست یا فازی تغییر نکرد و هیچ پذیرش رسمی ثبت نشد.

## شواهد واقعی

### ۱. همگام‌سازی و وضعیت

- `python -B tools/zn.py sync`: موفق؛ `HEAD = origin/main = 3b90c7004778ffcf7ab54e312ba7ba546c9f42bb`؛ `git status` تمیز.
- `python -B tools/zn.py whoami`: `writer-90d5da4e92` (نشست نویسنده فعال، `ZN_CLIENT=opencode`).
- `python -B tools/zn.py brief`: فاز `P0`، پذیرفته `11/18`، وظیفهٔ `P0-12`، مانع `host`؛ `P1` پذیرفته `0`.
- پروفایل محلی `.env` وجود ندارد؛ هیچ پروفایل خصوصی یا رمزی دریافت/ذخیره نشد.

### ۲. پاسخ زندهٔ P0 (بدون اتکا به آن برای TLS)

- درخواست به `/` و `/api/health/` روی `app.zeenet.ir`:
  - `HTTP/1.1 503 Service Unavailable`
  - `Content-Type: application/json; charset=utf-8`
  - `Cache-Control: no-store`، `X-Content-Type-Options: nosniff`، `Content-Length: 13`
  - `Server: LiteSpeed`
  - بدنه: `{"ok":false}`
- این خروجی با `passenger_wsgi.py:23-36` مطابقت دارد: Worker برنامه را اجرا کرده و چون `active()` مقدار `None` دارد، ۵۰۳ عمدی پیش از استقرار را برمی‌گرداند.
- SSLLabs خارجی نیز `httpStatusCode=503` را تأیید کرد.

### ۳. وضعیت TLS با اعتبارسنجی فعال (بدون `-k`)

- `openssl s_client -connect app.zeenet.ir:443 -servername app.zeenet.ir -brief`: `verify error:num=18:self-signed certificate`، `TLSv1.3`، گواهی همتا `CN=app.zeenet.ir`.
- Python `ssl.create_default_context()`: خطای `CERTIFICATE_VERIFY_FAILED: self-signed certificate`.
- SSLLabs خارجی: `status=READY`، `grade=T`، `gradeTrustIgnored=A`، `subject=CN=app.zeenet.ir` و `issuerSubject=CN=app.zeenet.ir` (خودامضا)، SAN شامل `app.zeenet.ir` و نام‌های cPanel، پشتیبانی TLS 1.2 و 1.3، فاقد OCSP Stapling و HSTS؛ زنجیره در Mozilla/Apple/Android/Java/Windows معتبر شناخته نشد («path does not chain to a trusted anchor»).
- نتیجه: شرط «HTTPS معتبر» برقرار نیست. اتصال با `curl -k` فقط برای مشاهدهٔ بدنهٔ HTTP استفاده شد و به‌عنوان شاهد TLS پذیرفته نیست.

### ۴. Mirror رسمی میزبان

- `https://mirror.mihanwebhost.com/` مخازن AlmaLinux/Rocky/CentOS/EPEL/Debian/Ubuntu و `auto-repo-config.sh` را دارد؛ مسیرهای `/simple/`، `/pypi/` و `/pypi/simple/` در دسترس نیستند (PyPI index ندارد).
- بررسی EPEL روی Mirror:
  - EPEL 10: `python3-fastapi-0.115.14`، `python3-starlette-0.47.0`، `python3-uvicorn-0.35.0`، `python3-a2wsgi-1.10.8`، `python3-pydantic-2.9.2`، `python3-pydantic-core-2.23.4`، `python3-redis-5.1.1`.
  - EPEL 9: `python3-redis-4.3.3`، `python3-pydantic-1.10.27`، `python3-asgiref-3.7.2`؛ بسته‌های `fastapi`، `uvicorn` و `starlette` موجود نیستند.
- روش پیشنهادی برای حساب اشتراکی cPanel (بدون root): ساخت Wheelhouse هش‌پذیر برای نسخه/معماری دقیق Python محیط مجازی و نصب آفلاین با `pip --no-index --find-links`؛ روش EPEL فقط در صورت root بودن و EL10 بودن میزبان با فعال‌سازی `auto-repo-config.sh` ممکن است.

### ۵. اعتبارسنجی محلی بیرون مخزن (نه آزمون میزبان)

- پوشهٔ محلی `zeenet-probe` بیرون از مخزن Git ساخته شد؛ شامل `probe_app.py`، `passenger_wsgi.py`، `local_check.py`، `probe_redis.py`، `requirements.txt` و Wheelhouseهای `wheelhouse-cp310` تا `wheelhouse-cp313`.
- venv محلی با `fastapi==0.115.14`، `uvicorn==0.35.0`، `a2wsgi==1.10.8`، `redis==5.1.1` نصب شد.
- `local_check.py` روی WSGI wrapper (`a2wsgi.ASGIMiddleware`): `GET /health` → 200، `GET /` → 200، `POST /echo` معتبر → 200 با متن فارسی، `POST /echo` نامعتبر → 422، مسیر ناموجود → 404.
- آزمون مستقیم ASGI با `uvicorn probe_app:app`: `GET /health` و `POST /echo` موفق.
- `probe_redis.py` در برابر سرور Mock RESP محلی: `PING`، `SET`، `GET`، `TTL` (انقضای واقعی پس از ۲.۵ ثانیه)، `DEL` موفق؛ **این آزمون Redis واقعی نیست**.
- Wheelhouseها با `pip download --only-binary=:all: --platform manylinux2014_x86_64` برای `cp310`، `cp311`، `cp312`، `cp313` ساخته شدند (هر کدام ۱۴ wheel، شامل `pydantic_core` سازگار با پلتفرم). بستار نصب آفلاین `cp312` با `pip install --no-index --find-links wheelhouse-cp312 ... --target` تأیید شد.

## موانع

- دسترسی مستقیم به Terminal/پنل میزبان در این محیط وجود ندارد و پروفایل خصوصی محلی (`.env`) موجود نیست؛ بنابراین اجرای واقعی FastAPI/ASGI روی Passenger، آزمون Restart/ماندگاری Worker و آزمون Redis روی هاست انجام نشد.
- گواهی خودامضای `app.zeenet.ir` مانع اعتبارسنجی TLS و `wire.healthy` (که `ssl.create_default_context()` را الزام می‌کند) است؛ تا صدور گواهی معتبر (مثلاً AutoSSL)، تست HTTPS معتبر نه برای P0 و نه برای probe ممکن نیست.
- وضعیت Redis روی هاست (وجود سرور/Socket اختصاصی، رمز، سقف حافظه و `maxclients`) نامعلوم است.
- نسخهٔ Python و سیستم‌عامل میزبان در این نشست مشخص نیست؛ Wheelhouse باید متناسب با `$PY -V` انتخاب شود (هر چهار نسخهٔ 3.10 تا 3.13 آماده است).

## نیازمندی‌ها و دستورات یک‌جا برای اجرای روی هاست

> این آزمون بیرون از درخت محصول و بستهٔ انتشار P0 و در مسیر جداگانهٔ `$HOME/zeenet-probe` است. مسیر `$HOME/zeenet` و برنامهٔ فعلی `app.zeenet.ir` نباید تغییر کند. هیچ رمز/پروفایل خصوصی نباید در Git یا گزارش قرار گیرد. برای HTTPS معتبر، ابتدا گواهی معتبر برای دامنهٔ probe صادر شود؛ استفاده از `curl -k` به‌عنوان شاهد TLS ممنوع است.

### ۰) اطلاعات پایه و پیش‌نیاز

```bash
set -euo pipefail
umask 077
PROBE_DIR="$HOME/zeenet-probe"
PROBE_URL="https://REPLACE_PROBE_HOST"   # زیردامنه یا مسیر جدا، نه ریشهٔ برنامهٔ P0
mkdir -p "$PROBE_DIR/tmp"
cd "$PROBE_DIR"
id -un; echo "$HOME"
head -n 6 /etc/os-release
command -v python3 && python3 -V || true
# مسیر Python محیط مجازی را از پنل Setup Python App / Application Manager یادداشت کنید:
# PY="$HOME/virtualenv/zeenet-probe/REPLACE/bin/python"
```

### ۱) فایل‌های probe (روی هاست، بیرون `~/zeenet`)

```bash
cat > "$PROBE_DIR/probe_app.py" <<'PY'
from __future__ import annotations
import os, time
from fastapi import FastAPI
from pydantic import BaseModel

BOOT_ID = f"{os.getpid()}-{time.time_ns()}"
app = FastAPI(title="ZeeNet ASGI Feasibility Probe")

class EchoIn(BaseModel):
    message: str

@app.get("/")
def root():
    return {"ok": True, "service": "zeenet-asgi-probe"}

@app.get("/health")
def health():
    return {"ok": True, "service": "zeenet-asgi-probe", "boot_id": BOOT_ID, "pid": os.getpid()}

@app.post("/echo")
def echo(item: EchoIn):
    return {"echo": item.message, "boot_id": BOOT_ID, "pid": os.getpid()}
PY

cat > "$PROBE_DIR/passenger_wsgi.py" <<'PY'
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from a2wsgi import ASGIMiddleware
from probe_app import app

application = ASGIMiddleware(app)
PY

cat > "$PROBE_DIR/requirements.txt" <<'TXT'
fastapi==0.115.14
uvicorn==0.35.0
a2wsgi==1.10.8
redis==5.1.1
TXT
```

### ۲) بستهٔ Redis probe (فقط stdlib، بدون وابستگی محصول)

```bash
cat > "$PROBE_DIR/probe_redis.py" <<'PY'
from __future__ import annotations
import argparse, json, os, secrets, socket, sys, time

class RespError(Exception):
    pass

class Resp:
    def __init__(self, sock):
        self.sock, self.buf = sock, b""
    def _line(self):
        while b"\r\n" not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk: raise RespError("connection closed")
            self.buf += chunk
        line, self.buf = self.buf.split(b"\r\n", 1)
        return line
    def _exact(self, n):
        while len(self.buf) < n + 2:
            chunk = self.sock.recv(4096)
            if not chunk: raise RespError("connection closed")
            self.buf += chunk
        data, self.buf = self.buf[:n], self.buf[n+2:]
        return data
    def read(self):
        line = self._line(); kind, rest = line[:1], line[1:]
        if kind == b"+": return rest.decode("utf-8", "replace")
        if kind == b"-": raise RespError(rest.decode("utf-8", "replace")[:200])
        if kind == b":": return int(rest)
        if kind == b"$":
            n = int(rest)
            return None if n < 0 else self._exact(n).decode("utf-8", "replace")
        if kind == b"*":
            n = int(rest)
            return None if n < 0 else [self.read() for _ in range(n)]
        raise RespError("unexpected RESP type")
    def command(self, *parts):
        out = [f"*{len(parts)}\r\n".encode()]
        for part in parts:
            data = part if isinstance(part, bytes) else str(part).encode("utf-8")
            out.append(f"${len(data)}\r\n".encode() + data + b"\r\n")
        self.sock.sendall(b"".join(out))
        return self.read()

def parse_info(text):
    keep = ("redis_version", "redis_mode", "os", "process_id", "tcp_port",
            "used_memory", "used_memory_human", "used_memory_peak_human",
            "maxmemory", "maxmemory_human", "maxmemory_policy", "mem_fragmentation_ratio",
            "connected_clients", "blocked_clients", "maxclients")
    out = {}
    for line in (text or "").splitlines():
        if ":" in line and not line.startswith("#"):
            k, v = line.split(":", 1)
            if k in keep: out[k] = v
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unix")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=6379)
    ap.add_argument("--timeout", type=float, default=5.0)
    args = ap.parse_args()
    result = {"ok": False, "transport": "unix" if args.unix else f"tcp://{args.host}:{args.port}"}
    sock = None
    try:
        if args.unix:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(args.timeout); sock.connect(args.unix)
        else:
            sock = socket.create_connection((args.host, args.port), timeout=args.timeout)
        r = Resp(sock)
        password = os.environ.get("ZN_REDIS_PASSWORD")
        if password:
            r.command("AUTH", password); result["auth"] = "ok"
        result["ping"] = r.command("PING")
        result["info"] = {
            "server": parse_info(r.command("INFO", "server")),
            "memory": parse_info(r.command("INFO", "memory")),
            "clients": parse_info(r.command("INFO", "clients")),
        }
        try:
            result["config"] = r.command("CONFIG", "GET", "maxmemory", "maxmemory-policy", "maxclients")
        except RespError as exc:
            result["config_error"] = str(exc)
        token = secrets.token_hex(8)
        key, short_key, value = f"zn:probe:{token}", f"zn:probe:{token}:ttl", f"value-{token}"
        result["set"] = r.command("SET", key, value)
        result["get"] = r.command("GET", key)
        result["ttl_set"] = r.command("SET", short_key, value, "EX", "2")
        result["ttl_value"] = r.command("TTL", short_key)
        time.sleep(2.5)
        result["expired_get"] = r.command("GET", short_key)
        result["del"] = r.command("DEL", key)
        assert result["ping"] == "PONG"
        assert result["get"] == value and result["del"] == 1
        assert isinstance(result["ttl_value"], int) and 0 < result["ttl_value"] <= 2
        assert result["expired_get"] is None
        result["ok"] = True
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
    finally:
        if sock is not None:
            try: sock.close()
            except OSError: pass
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 2

if __name__ == "__main__":
    sys.exit(main())
PY
```

### ۳) نصب وابستگی‌ها با Wheelhouse (توصیه‌شده) یا Mirror

روی دستگاه ساخت، برای نسخهٔ دقیق Python میزبان (مثلاً `cp312`):

```bash
# PYVER و ABI را از "$PY -V" روی هاست تعیین کنید (3.10/3.11/3.12/3.13)
python3 -m pip download --only-binary=:all: --dest wheelhouse-cp312 \
  --platform manylinux2014_x86_64 --python-version 3.12 --implementation cp --abi cp312 \
  -r requirements.txt
# محتوای wheelhouse-cp312 و requirements.txt را به $PROBE_DIR منتقل کنید
```

روی هاست (فایل‌های wheelhouse-cpNNN و requirements.txt در `$PROBE_DIR` قرار گرفته‌اند):

```bash
# ABI نمایش داده‌شده در نام Wheelhouse باید با نسخهٔ "$PY -V" یکی باشد
"$PY" -m pip install --no-index --only-binary=:all: \
  --find-links "$PROBE_DIR/wheelhouse-cpNNN" -r "$PROBE_DIR/requirements.txt"
"$PY" -c "import fastapi, uvicorn, a2wsgi, pydantic, starlette, redis; print('deps-ok', fastapi.__version__, uvicorn.__version__)"
```

گزینهٔ Mirror فقط برای root و میزبان EL10 (EPEL9 فاقد FastAPI/Uvicorn است):

```bash
# فقط توسط root/پشتیبانی روی EL10؛ برای venv اشتراکی معمولاً مناسب نیست
bash <(curl -fsSL http://mirror.mihanwebhost.com/auto-repo-config.sh)
dnf --enablerepo=mwh-epel install python3-fastapi python3-uvicorn python3-a2wsgi python3-redis
```

### ۴) ثبت برنامه در پنل و آزمون FastAPI/ASGI

در Setup Python App / Application Manager:

- Application Root: `zeenet-probe` (جدا از `zeenet` و `zeenet/app_root`)
- Startup file: `passenger_wsgi.py` — Entry point: `application`
- Application URL: `$PROBE_URL` (زیردامنه یا مسیر جدا؛ ریشهٔ `app.zeenet.ir` را تغییر ندهید)
- Python: 3.10+؛ گواهی TLS معتبر باید برای دامنهٔ probe فعال باشد.

```bash
# اعتبارسنجی TLS (بدون -k؛ باید بدون خطا 200 بدهد)
curl -fsS --max-time 15 "$PROBE_URL/health"
curl -fsS --max-time 15 -H 'Content-Type: application/json' \
  -d '{"message":"سلام ASGI"}' "$PROBE_URL/echo"

# آزمون Restart و ماندگاری Worker
"$PY" - <<'PY'
import json, os, time, urllib.request
base = os.environ["PROBE_URL"].rstrip("/")
def health():
    with urllib.request.urlopen(base + "/health", timeout=10) as r:
        return r.status, json.load(r)
s1, h1 = health()
print("before_restart", s1, h1)
time.sleep(35)
s2, h2 = health()
print("after_idle_35s", s2, h2, "same_worker", h1["boot_id"] == h2["boot_id"])
PY

touch "$PROBE_DIR/tmp/restart.txt"
sleep 3
"$PY" - <<'PY'
import json, os, urllib.request
base = os.environ["PROBE_URL"].rstrip("/")
with urllib.request.urlopen(base + "/health", timeout=10) as r:
    print("after_restart", r.status, json.load(r))
PY

# چند درخواست متوالی/هم‌زمان برای پایداری Worker
for i in $(seq 1 10); do curl -fsS --max-time 10 "$PROBE_URL/health"; echo; done
```

اگر برنامه در Passenger خطا داد، ابتدا `stderr.log` مسیر برنامه را ببینید و برای تفکیک مشکل وابستگی از Passenger، موقتاً روی loopback تست کنید و سپس پردازش را متوقف کنید:

```bash
"$PY" -m uvicorn probe_app:app --host 127.0.0.1 --port 8765 &
UV_PID=$!
sleep 2
curl -fsS http://127.0.0.1:8765/health
kill "$UV_PID"; wait "$UV_PID" 2>/dev/null || true
```

### ۵) آزمون Redis (فقط اگر Redis/Socket در دسترس باشد)

```bash
command -v redis-cli && redis-cli --version || true
ls -l /var/run/redis*.sock /run/redis*.sock /var/run/redis/redis.sock "$HOME"/.redis*.sock 2>/dev/null || true
ss -ltn 2>/dev/null | grep -E ':(6379|6380)\b' || true
ss -lxn 2>/dev/null | grep -i redis || true

# اگر رمز لازم است، فقط به‌صورت مخفی در همان ترمینال بگیرید (در لاگ/Git نرود)
# read -rs ZN_REDIS_PASSWORD; export ZN_REDIS_PASSWORD

# مسیر Socket یا host/port واقعی را جایگزین کنید:
"$PY" "$PROBE_DIR/probe_redis.py" --unix /REPLACE/redis.sock
# یا: "$PY" "$PROBE_DIR/probe_redis.py" --host 127.0.0.1 --port 6379
# unset ZN_REDIS_PASSWORD

# معادل با redis-cli در صورت نصب بودن:
# redis-cli -s /REPLACE/redis.sock PING
# redis-cli -s /REPLACE/redis.sock SET zn:probe:test ok EX 60
# redis-cli -s /REPLACE/redis.sock TTL zn:probe:test
# redis-cli -s /REPLACE/redis.sock GET zn:probe:test
# redis-cli -s /REPLACE/redis.sock INFO memory | grep -E 'used_memory_human|maxmemory|maxmemory_policy'
# redis-cli -s /REPLACE/redis.sock INFO clients | grep -E 'connected_clients|maxclients'
# redis-cli -s /REPLACE/redis.sock CONFIG GET maxmemory maxmemory-policy maxclients
```

اگر Redis یا Socket اختصاصی وجود نداشت، نتیجه «در دسترس نیست» ثبت شود و هیچ بسته/سرویسی روی حساب اشتراکی نصب نشود.

### ۶) پاک‌سازی پس از آزمون

```bash
# توقف پردازش‌های آزمایشی (در صورت اجرا) و حذف ثبت برنامهٔ probe از پنل
# سپس حذف فایل‌های probe بیرون از مسیر محصول:
rm -rf "$PROBE_DIR"
# مسیر "$HOME/zeenet" و برنامهٔ P0 دست‌نخورده باقی می‌ماند.
```

## تصمیم موقت معماری

- FastAPI/ASGI از نظر فنی روی Passenger/LiteSpeed از طریق لایهٔ WSGI (`a2wsgi.ASGIMiddleware`) قابل اجراست و در آزمون محلی wrapper سالم بود؛ اما تصمیم نهایی منوط به اجرای واقعی روی هاست و تأیید Restart/ماندگاری Worker است.
- پیش از هر تصمیم معماری، باید گواهی TLS معتبر برای دامنه و دسترسی Terminal/پروفایل خصوصی فراهم شود؛ Redis نیز تا مشخص‌شدن وجود/محدودیت‌های واقعی سرور یا Socket، در معماری محصول وارد نشود.
- هیچ پذیرش رسمی یا تغییر فازی در این مرحله انجام نشد.
