"""Private, local P0 dashboard. Only the launcher supplies client events."""
from datetime import datetime, timezone, timedelta
from html import escape
import json
from pathlib import Path
import re
import subprocess

from .host import protocol

CLIENTS = {'opencode': 'OpenCode', 'claude': 'Claude Code', 'codex': 'Codex', 'terminal': 'Terminal'}
EVENTS = {'start': 'شروع', 'change': 'تغییر فایل', 'note': 'ثبت گزارش',
          'finish': 'پایان نوبت', 'blocked': 'توقف'}
UNKNOWN = 'نامشخص'


def _phase(root):
    data = protocol.decode(protocol.read(root / '.zeenet/state/phases.json', 1_000_000))
    phases = data['phases']
    ids = ['P' + str(i) for i in range(12)]
    if [p['id'] for p in phases] != ids:
        return UNKNOWN
    states = [p['status'] for p in phases]
    i = states.count('done')
    if states == ['done'] * i + ['active'] + ['pending'] * (11 - i):
        return ids[i]
    if i == 12:
        return 'تکمیل'
    return UNKNOWN


def _git(root):
    # Avoid showing an unrelated parent repository.
    if not (root / '.git').is_dir() or (root / '.git').is_symlink():
        return UNKNOWN
    value = subprocess.check_output(['git', '--no-replace-objects', 'rev-parse', '--verify', 'HEAD'],
                                    cwd=root, timeout=5, stderr=subprocess.DEVNULL).decode().strip()
    return value[:12] if re.fullmatch('[a-f0-9]{40}', value) else UNKNOWN


def _score(root):
    path = root / '.zeenet/scores/monitor.jsonl'
    if path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1:
        return UNKNOWN
    with path.open('rb') as stream:
        stream.seek(max(0, path.stat().st_size - 32768))
        lines = stream.read(32768).splitlines()
    row = json.loads(lines[-1])
    score = row['score']
    if type(score) is not int or not 0 <= score <= 100:
        return UNKNOWN
    if row['status'] not in ('checked', 'blocked', 'deleted'):
        return UNKNOWN
    return str(score) + ' / 100'


def _build(root):
    folder = root / 'release'
    if folder.resolve() != folder:
        return UNKNOWN
    paths = (p for p in folder.glob('zeenet-p0-*.tar') if
             re.fullmatch('zeenet-p0-[0-9a-f]{40}[.]tar', p.name) and not p.is_symlink())
    path = max(paths, key=lambda p: p.stat().st_mtime_ns)
    revision = path.stem.removeprefix('zeenet-p0-')
    if protocol.read(path) != protocol.archive(revision):
        return UNKNOWN
    return protocol.version(revision)[:15]


def _live(root):
    item = protocol.decode(protocol.read(root / '.zeenet/local/live.json'))
    value = item['version']
    if item.get('verified') is True and re.fullmatch('p0-[a-f0-9]{40}', value) and value != 'p0-' + '0'*40:
        return value[:15]
    return UNKNOWN


def _display(fn, root):
    try:
        return escape(fn(root))
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError,
            RecursionError, RuntimeError, subprocess.SubprocessError):
        return UNKNOWN


def render_local(root: Path, client: str, event: str) -> Path:
    """Atomic static snapshot. Unknown telemetry does not authorize or block a deployment."""
    if client not in CLIENTS or event not in EVENTS:
        raise ValueError('Unknown launcher event or client.')
    root = Path(root).resolve()
    folder = root / '.zeenet/local'
    if folder.resolve() != folder:
        raise ValueError('Unsafe local directory.')
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = folder / 'cockpit.html'
    fields = [('فاز جاری', _phase), ('نمرهٔ آخرین فایل', _score), ('ثبت محلی Git', _git),
              ('آخرین بستهٔ محلی', _build), ('آخرین نسخهٔ تأییدشده روی تست', _live)]
    cards = ''.join(f'<div><dt>{label}</dt><dd><bdi>{_display(fn, root)}</bdi></dd></div>'
                    for label, fn in fields)
    now = datetime.now(timezone(timedelta(hours=3, minutes=30))).strftime('%Y-%m-%d %H:%M:%S')
    page = f"""<!doctype html>
<html lang="fa" dir="rtl"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta http-equiv="refresh" content="5"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>زی‌نت | وضعیت محلی</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f4f7f7;color:#153b3e;font:15px/1.9 Tahoma,sans-serif}}
main{{margin:6vh auto;padding:0 6%;max-width:980px}}h1{{font-size:26px}}
header{{padding:22px;border-radius:14px;background:#153b3e;color:white}}
h2{{margin:0;font-size:19px}}p{{color:#475f65}}dl{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}}
dl div{{padding:20px;border:1px solid #d5e0e0;border-radius:14px;background:white}}
dt{{font-size:14px}}dd{{margin:5px 0 0;font:700 19px/1.7 monospace;color:#086654;overflow-wrap:anywhere}}
</style><main><h1>زی‌نت · وضعیت محلی</h1>
<header><h2>{CLIENTS[client]} · {EVENTS[event]}</h2>
آخرین رویداد راه‌انداز به وقت تهران · <bdi>{now}</bdi></header>
<dl>{cards}</dl>
<p>این صفحه هر ۵ ثانیه از همین دستگاه بازخوانی می‌شود. رویدادها از راه‌انداز می‌آیند.
فعالیت درون مدل و سلامت لحظه‌ای هاست در این صفحه سنجیده نمی‌شود.</p>
</main></html>"""
    protocol.write(file, page.encode('utf-8'))
    return file
