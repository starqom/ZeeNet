"""Generate the read-only, standalone ZeeNet team record. No network or clock.

The coordinator verifies receipt ancestry and digests before rendering. Rendering
also rejects structural inconsistencies, missing rows, and checkbox drift.
"""
import argparse
import base64
from datetime import datetime
import hashlib
from html import escape
import json
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SIZES = (18, 14, 10, 9, 7, 9, 12, 11, 6, 6, 9, 7)
STATUSES = {'ok': 'تأییدشده', 'work': 'در حال انجام', 'block': 'مسدود', 'todo': 'در انتظار'}
PHASES = {'active': 'در حال اجرا', 'done': 'تکمیل‌شده', 'pending': 'در انتظار'}
REASONS = dict(remote='مخزن تیم', host='هاست آزمایشی', access='دسترسی', decision='تصمیم مالک',
               tests='آزمون', report='گزارش', tool='ابزار', review='بازبینی', dependency='پیش‌نیاز',
               source='منبع', conflict='تعارض')
TITLES = re.compile(r'^## (P\d+) — (.+)$', re.M)
ITEMS = re.compile(r'^- \[([ x])\] `(P\d+-\d\d)` \*\*(.+?)\*\* — (.+?) *\n +\*شاهد پذیرش\* — (.+)$', re.M)


def need(valid, message):
    if not valid:
        raise ValueError(message)


def read(root, rel):
    path = root / rel
    need(path.resolve() == path and path.is_file() and path.stat().st_size <= 2_000_000,
         'Missing or unsafe progress input: ' + rel)
    return path.read_text(encoding='utf-8-sig')


def fa(number):
    return str(number).translate(str.maketrans('0123456789.', '۰۱۲۳۴۵۶۷۸۹٫'))


def percent(n, total):
    tenth = (n * 1000 + total // 2) // total
    return fa(str(tenth // 10) + ('.' + str(tenth % 10) if tenth % 10 else '')) + '٪'


def stamp(value):
    if not value:
        return ''
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    need(parsed.tzinfo is not None, 'Timestamps must include timezone.')
    iso = parsed.isoformat(timespec='seconds')
    return f'<time dir="ltr" datetime="{iso}" title="{iso}">{iso}</time>'


def text(value):
    need(isinstance(value, str), 'A display field must be a string.')
    # Markdown formatting markers are not interpreted as active HTML.
    return escape(value.strip().replace('`', '').replace('**', ''))


def field(source, label):
    values = re.findall(r'^(?:> )?\*\*' + re.escape(label) + r'\*\* — (.+)$', source, re.M)
    need(len(values) == 1, 'Missing or duplicate phase guidance: ' + label)
    return text(values[0])


def item_markup(entry, row):
    tick, key, role, task, evidence = entry
    status = row.get('s', 'todo')
    need(status in STATUSES and (tick == 'x') == (status == 'ok'), 'Check row ' + key)
    info = []
    if status == 'ok':
        receipt = row.get('receipt', '')
        need(re.fullmatch(r'\.zeenet/reports/[A-Za-z0-9_-]+\.(?:json|md|txt)', receipt),
             'Missing receipt: ' + key)
        info.append('<bdi>' + text(receipt) + '</bdi>')
    if status == 'block':
        reason = row.get('reason', '')
        need(reason, 'Missing blocker: ' + key)
        info.append('مانع · ' + text(REASONS.get(reason, reason)))
    if row.get('at'):
        info.append(stamp(row['at']))
    note = '<div class="note">' + ' · '.join(info) + '</div>' if info else ''
    return f"""<li id="{key}" data-status="{status}">
<div class="id"><bdi>{key}</bdi><span>{text(role)}</span></div>
<div class="task"><p>{text(task)}</p><p class="proof"><strong>شاهد پذیرش</strong> {text(evidence)}</p>{note}</div>
<span class="tag {status}">{STATUSES[status]}</span></li>"""


def phase_markup(title, body, phase, rows, expected):
    key, state = phase['id'], phase['status']
    entries = ITEMS.findall(body)
    need([e[1] for e in entries] == expected, 'Malformed or missing task in ' + key)
    total = len(entries)
    count = sum(rows.get(code, {}).get('s') == 'ok' for code in expected)
    need(state != 'done' or count == total, 'Incomplete closed phase.')
    tasks = '\n'.join(item_markup(e, rows.get(e[1], {})) for e in entries)
    goal = field(body, 'خروجی')
    prerequisite = field(body, 'شرط شروع')
    gate = field(body, 'شرط پایان ' + key)
    progress = percent(count, total)
    return f"""<section class="phase {state}" id="{key}">
<h2><button class="toggle" type="button" aria-expanded="true" aria-controls="tasks-{key}">
<bdi class="number">{key}</bdi><span class="title">{text(title)}</span>
<span class="tag {state}">{PHASES[state]}</span>
<span class="progress">{fa(count)} از {fa(total)} · {progress}
<progress value="{count}" max="{total}" aria-label="پیشرفت {key}"></progress></span>
</button></h2>
<p class="goal">{goal}</p>
<div class="body" id="tasks-{key}">
<p class="boundary"><strong>شرط شروع</strong> {prerequisite}</p>
<ol>{tasks}</ol>
<p class="boundary"><strong>شرط پایان {key}</strong> {gate}</p>
</div></section>"""


def handoff(root):
    data = json.loads(read(root, '.zeenet/state/handoff.json'))
    need(isinstance(data, dict), 'Invalid handoff.')
    fields = [('actor', 'تحویل‌دهنده'), ('tool', 'ابزار'), ('revision', 'آخرین نسخهٔ بررسی‌شده'),
              ('tests', 'آزمون‌ها'), ('blockers', 'موانع')]
    lines = ''.join(f'<div><dt>{label}</dt><dd><bdi>{text(data.get(k) or "ثبت نشده")}</bdi></dd></div>'
                    for k, label in fields)
    notes = []
    for key, name, label in [('summary', 'HANDOFF.md', 'آخرین فعالیت'), ('next', 'NEXT_TASK.md', 'گام بعدی')]:
        value = data.get(key, '')
        if not value and (root / name).is_file():
            value = re.sub(r'^#+ .+\n?', '', read(root, name), flags=re.M)
        notes.append(f'<div><h3>{label}</h3><p>{text(value or "ثبت نشده")}</p></div>')
    return f"""<section class="handoff">
<div class="line"><h2>تحویل نوبت</h2><span>زمان تهران · {stamp(data.get("at")) or "ثبت نشده"}</span></div>
<div class="notes">{''.join(notes)}</div><dl>{lines}</dl></section>"""


def render(root: Path) -> str:
    root = root.resolve()
    rows = json.loads(read(root, '.zeenet/state/checklist.json'))['rows']
    phases = json.loads(read(root, '.zeenet/state/phases.json'))['phases']
    md = read(root, 'ZeeNet_Phase_Checklist_FA.md')
    headings = list(TITLES.finditer(md))
    keys = [f'P{i}' for i in range(len(SIZES))]
    need([p['id'] for p in phases] == [h[1] for h in headings] == keys, 'Unexpected phases.')
    states = [p['status'] for p in phases]
    done = states.count('done')
    active = states.count('active')
    need(active <= 1 and states == ['done'] * done + ['active'] * active +
         ['pending'] * (len(keys) - done - active), 'Inconsistent phase states.')
    current = keys[done] if active else ('تکمیل پروژه' if done == len(keys) else 'در انتظار آغاز')
    sections, options, valid = [], [], set()
    for i, (phase, h) in enumerate(zip(phases, headings)):
        ids = [f'{h[1]}-{j:02}' for j in range(1, SIZES[i] + 1)]
        valid.update(ids)
        end = headings[i + 1].start() if i + 1 < len(keys) else len(md)
        body = md[h.end():end]
        sections.append(phase_markup(h[2], body, phase, rows, ids))
        options.append(f'<option value="{h[1]}">{h[1]} · {text(h[2])}</option>')
    need(set(rows) <= valid and len(ITEMS.findall(md)) == len(valid), 'Unexpected checklist items.')
    counts = {s: sum(rows.get(k, {}).get('s', 'todo') == s for k in valid) for s in STATUSES}
    total, completed = len(valid), counts['ok']
    pct = percent(completed, total)
    metrics = ''.join(f'<div class="metric {s}"><strong>{fa(counts[s])}</strong> {label}</div>'
                      for s, label in STATUSES.items())
    statuses = ''.join(f'<option value="{s}">{label}</option>' for s, label in STATUSES.items())
    digest = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode('ascii')
    return f"""<!doctype html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{digest}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>زی‌نت | گزارش پیشرفت و تحویل تیم</title><style>{STYLE}</style></head>
<body><main><header class="line"><div class="brand"><bdi>Z</bdi> زی‌نت <span>گزارش تیم</span></div>
<button type="button" id="print">چاپ کامل · A4</button></header>
<div class="line intro"><h1>پیشرفت پروژه</h1><span>فاز جاری · <bdi>{current}</bdi></span></div>
<div class="summary"><div class="meter"><div class="line"><strong>{pct}</strong>
<span>{fa(completed)} از {fa(total)} مورد</span></div>
<progress aria-label="پیشرفت کل" value="{completed}" max="{total}"></progress></div>{metrics}</div>
{handoff(root)}
<div class="line tools"><h2>چک‌لیست فازها</h2>
<div class="actions"><button id="all" type="button">باز کردن همه</button>
<button id="none" type="button">بستن همه</button></div></div>
<div class="controls"><input type="search" id="q" placeholder="جست‌وجوی عنوان، شناسه، مسئول یا شاهد" aria-label="جست‌وجو">
<select id="stage" aria-label="انتخاب فاز"><option value="">همهٔ فازها</option>{''.join(options)}</select>
<select id="status" aria-label="وضعیت"><option value="">همهٔ وضعیت‌ها</option>{statuses}</select>
<button type="button" id="clear">پاک کردن</button></div>
<p class="notice">پیشرفت از تعداد تیک‌های تأییدشده محاسبه می‌شود. برای تغییر وضعیت، شواهد را در پروژه ثبت کنید.</p>
<output id="result" aria-live="polite"></output>
{''.join(sections)}
<footer>زی‌نت · گزارش فقط‌خواندنی · {fa(len(keys))} فاز · {fa(total)} مورد</footer>
</main><script>{SCRIPT}</script></body></html>
"""


STYLE = """
*{box-sizing:border-box} :root{--ink:#172e35;--muted:#506570;--line:#d6e0e1;--teal:#086654;--paper:#fff}
body{margin:0;color:var(--ink);background:#f4f7f7;font:15px/1.94 Tahoma,"Noto Sans Arabic",sans-serif;overflow-wrap:anywhere}
main{width:min(1120px,94%);margin:auto}h1,h2,h3,p,dl,ol,dd{margin:0}
h1{font-size:clamp(23px,3vw,34px);letter-spacing:-.4px}h2{font-size:20px}h3{font-size:14px;color:var(--teal)}
button,select,input{font:inherit;color:inherit;border:1px solid #c1d0d1;background:white;border-radius:9px;min-width:0;padding:7px 15px}
button{cursor:pointer}button:hover{background:#eff8f5}:focus-visible{outline:3px solid #1485bb;outline-offset:3px}
.line,.brand,.actions{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header{border-bottom:1px solid var(--line);padding:19px 0}.brand{font-size:19px;font-weight:bold}
.brand bdi{background:var(--teal);color:white;border-radius:9px;font:bold 22px/36px Arial;text-align:center;width:36px}
.brand span,.handoff .line span,.notice,footer,output{font-size:13px;font-weight:400;color:var(--muted)}
.brand span{padding-inline-start:12px;border-inline-start:1px solid var(--line)}
#print{background:var(--ink);color:white;border:0}#print:hover{background:var(--teal)}
.intro{margin:24px 0 12px}.intro span{font-size:14px}.intro bdi{color:var(--teal);font-weight:bold}
.summary,.handoff,.phase{background:var(--paper);border:1px solid var(--line);border-radius:16px}
.summary{display:grid;grid-template-columns:2.5fr repeat(4,1fr);align-items:stretch;overflow:hidden}
.meter{background:#153b3e;color:#effffd;padding:20px 24px}.meter strong{font-size:30px}
progress{display:block;width:100%;height:7px;border:0;border-radius:8px;overflow:hidden;background:#dfe9e8;accent-color:#07916d}
progress::-webkit-progress-bar{background:#dfe9e8}progress::-webkit-progress-value{background:#07916d}
.meter progress{margin-top:8px;background:#486569}.meter progress::-webkit-progress-bar{background:#486569}
.meter progress::-webkit-progress-value{background:#66dfba}
.metric{display:grid;align-content:center;justify-items:center;font-size:14px;padding:12px;border-inline-start:1px solid var(--line)}
.metric strong{font-size:26px;line-height:1.55}.metric.ok,.tag.ok{color:#046047}.metric.block,.tag.block{color:#9e3b27}
.metric.work,.tag.work{color:#195e94}.metric.todo,.tag.todo{color:var(--muted)}
.handoff{margin:18px 0 26px;padding:18px 24px}.handoff h2{font-size:17px}
.notes{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin:14px 0}.notes p{white-space:pre-line}
dl{border-top:1px solid var(--line);padding-top:12px;display:grid;grid-template-columns:1fr 1fr 1.6fr 2fr 1.5fr;gap:12px}
dt{color:var(--muted);font-size:12px}dd{font-size:13px}dd bdi{unicode-bidi:isolate}
.controls{margin:12px 0 4px;display:grid;grid-template-columns:2fr 1.3fr 1fr auto;gap:10px}
.controls input{width:100%}.controls select{width:100%;text-overflow:ellipsis}
.actions button,.controls button{font-size:13px;min-height:42px}
.notice,output{display:block;padding:4px 0}output:empty{display:none}
.phase{margin:12px 0;overflow:hidden}.phase.active{border-color:#5a9e90}
.toggle{width:100%;text-align:right;border:none;padding:17px 22px 10px;display:grid;align-items:center;gap:16px;
grid-template-columns:54px minmax(0,1fr) auto 124px 20px;font-size:17px}
.toggle:focus-visible{outline-offset:-4px}.number{font:600 16px/36px monospace;border-radius:8px;background:#edf2f2;text-align:center}
.active .number{background:var(--teal);color:white}.tag{font-size:12px;line-height:1.8;background:#edf1f3;color:#4b606b;
border-radius:6px;padding:4px 10px;white-space:nowrap;justify-self:start;font-weight:500}
.tag.active,.tag.ok{color:var(--teal);background:#def6ec}.tag.work{background:#e2f1ff}.tag.block{background:#ffebe6}
.tag.done{color:#08634b;background:#def6ec}.progress{font-size:12px;font-weight:400;text-align:center}
.progress progress{margin-top:4px;height:5px}.toggle::after{content:"";border:solid var(--muted);border-width:0 2px 2px 0;
width:8px;height:8px;transform:rotate(225deg);justify-self:center}
.toggle[aria-expanded=false]::after{transform:rotate(45deg)}.goal{color:var(--muted);padding:0 22px 15px;font-size:14px}
.boundary{background:#f3f8f7;padding:12px 22px;color:#294c4c;font-size:14px}
.boundary strong,.proof strong{margin-inline-end:7px}.boundary strong{color:var(--teal)}
ol{list-style:none;padding:0 22px}li{display:grid;grid-template-columns:104px 1fr 106px;gap:14px;align-items:start;padding:17px 0}
li+li{border-top:1px solid var(--line)}li .tag{justify-self:end}
.id bdi{display:block;font:600 14px/1.9 monospace}.id span,.proof,.note{font-size:13px;color:var(--muted)}
.proof{margin-top:5px}.note{margin-top:4px;color:var(--teal)}footer{padding:18px 0 32px;text-align:center}
@media screen{.collapsed .body,.omit{display:none}}
@media screen and (max-width:780px){
.summary{grid-template-columns:repeat(4,1fr)}.metric{padding:8px 0;font-size:12px}.meter{grid-column:1/-1;padding:10px 18px}
.notes,.controls,dl{grid-template-columns:1fr 1fr;gap:9px}.controls input{grid-column:1/-1}
.controls button{grid-column:1/-1}.toggle{grid-template-columns:48px 1fr auto;gap:10px;padding:13px 15px;font-size:15px}
.title{grid-column:2/4}.toggle::after{grid-column:3;grid-row:2}.progress{grid-column:1;grid-row:2;width:84px;white-space:nowrap}
.toggle .tag{grid-column:2;grid-row:2;margin-inline-start:44px}.goal,.boundary{padding-inline:15px}
ol{padding:0 15px}li{grid-template-columns:1fr auto;gap:7px}.id bdi{display:inline-block;margin-inline-end:12px}
.task{grid-row:2;grid-column:1/-1}.handoff{padding:14px}.brand{gap:7px}.actions{gap:6px}}
@media screen and (max-width:500px){
body{font-size:14px}.brand span{display:none}.notes{grid-template-columns:1fr}.handoff h2{font-size:16px}
.controls input,.controls select{font-size:13px;padding:10px 8px}dl div:nth-child(n+3){grid-column:1/-1}
.actions button{padding:6px 9px}.metric{font-size:11px}.line{gap:6px}.meter strong{font-size:24px}}
@page{size:A4 portrait;margin:13mm 12mm 15mm;@bottom-center{content:counter(page) " / " counter(pages);font:9pt sans-serif}}
@media print{
body{font:9pt/1.55 Tahoma,"Noto Sans Arabic",sans-serif;color:black;background:white}main{width:100%}
#print,.actions,.controls,output,.toggle::after,progress,footer,.brand bdi{display:none}
header{padding:0 0 3mm}.intro{margin:3mm 0}h1{font-size:17pt}h2,.brand{font-size:13pt}.handoff h2{font-size:12pt}
.handoff,.phase,.summary{border-radius:0;overflow:visible}.summary,.notes,dl,li,.toggle{display:block}
.meter,.metric{display:inline-block;background:white;color:black;padding:1mm 3mm;font-size:9pt}
.meter strong,.metric strong{font-size:10pt}.meter .line{display:inline}.meter strong{margin-left:3mm}
.handoff{padding:3mm;margin:4mm 0}.notes{margin:1mm 0}.notes h3,.notes p,dt,dd,dl div{display:inline;font-size:9pt}
.notes h3::after,dt::after{content:" · "}.notes div{margin:1mm 0}dl{padding:1mm 0}dl div{margin-inline-end:3mm}
.phase{border:none;margin:5mm 0}.phase h2,.boundary:first-child,.goal,.tools{break-after:avoid}
.toggle{padding:1mm 0;font-size:12pt;border-block:1pt solid #536c70;border-radius:0}
.number,.tag,.progress{display:inline-block;font:600 9pt/1.5 sans-serif;padding:0 1.5mm;margin-inline-end:2mm}
.active .number,.number,.tag{background:white!important;color:black!important}
.goal,.boundary{padding:1mm 0;font-size:9pt}ol{padding:0}li{break-inside:avoid;padding:2mm 0}
.id,.id bdi,.task,.task p:first-child{display:inline;font-size:9pt}
.id span,.proof,.note{font-size:8pt}.id span,.id bdi{margin-inline-end:2mm}
.proof,.note{margin:0}.tag{border:.5pt solid #999;font-size:8pt}li .tag{margin:0}
.boundary:last-child{break-before:avoid}.notice{font-size:8pt}}
"""

SCRIPT = r"""
'use strict';
const byId=id=>document.getElementById(id);
const phases=Array.from(document.querySelectorAll('.phase'));
const number=new Intl.NumberFormat('fa-IR');
try {
  const format=new Intl.DateTimeFormat('fa-IR-u-ca-persian',{
    timeZone:'Asia/Tehran',year:'numeric',month:'2-digit',day:'2-digit',
    hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  document.querySelectorAll('time').forEach(t=>{t.textContent=format.format(new Date(t.dateTime))});
} catch { /* ISO dates remain visible if the Persian calendar is unavailable. */ }
const normal=s=>s.toLowerCase().replace(/[يى]/g,'ی').replace(/ك/g,'ک')
  .replace(/[۰-۹٠-٩]/g,d=>String(d.charCodeAt(0)&15)).replace(/[\s\u200c\u064b-\u065f]/g,'');
const expand=(phase,open)=>{
  phase.classList.toggle('collapsed',!open);
  phase.querySelector('button').setAttribute('aria-expanded',String(open));
};
phases.forEach(phase=>{
  expand(phase,phase.classList.contains('active'));
  phase.querySelector('button').addEventListener('click',()=>expand(phase,phase.classList.contains('collapsed')));
});
const search=()=>{
  const q=normal(byId('q').value),status=byId('status').value,stage=byId('stage').value;
  const filtering=q||status||stage;
  let found=0;
  phases.forEach(phase=>{
    const same=!stage||stage===phase.id;
    const match=normal(phase.querySelector('.title').textContent+' '+phase.id).includes(q);
    let count=0;
    phase.querySelectorAll('li').forEach(row=>{
      const show=same&&(!status||row.dataset.status===status)&&(match||normal(row.textContent).includes(q));
      row.classList.toggle('omit',!show);
      if (show) count++;
    });
    found+=count;
    phase.classList.toggle('omit',count===0);
    expand(phase,filtering?count>0:phase.classList.contains('active'));
  });
  byId('result').textContent=filtering?(found?number.format(found)+' مورد مطابق فیلترها':'موردی پیدا نشد'):'';
};
byId('q').addEventListener('input',search);
['stage','status'].forEach(id=>byId(id).addEventListener('change',search));
byId('clear').addEventListener('click',()=>{
  ['q','stage','status'].forEach(id=>{byId(id).value=''});
  search();byId('q').focus();
});
['all','none'].forEach(id=>byId(id).addEventListener('click',()=>phases.forEach(p=>expand(p,id==='all'))));
byId('print').addEventListener('click',()=>window.print());
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Regenerate PROGRESS.html atomically')
    args = parser.parse_args()
    output = ROOT / 'PROGRESS.html'
    need(output.resolve() == output, 'Refusing to follow output link.')
    data = render(ROOT).encode('utf-8')
    if not output.exists() or output.read_bytes() != data:
        need(args.write, 'PROGRESS.html is missing or stale. Run with --write.')
        with tempfile.NamedTemporaryFile(dir=ROOT, prefix='.zn-view-', delete=False) as f:
            tmp = Path(f.name)
            try:
                f.write(data)
                f.close()
                tmp.replace(output)
            finally:
                tmp.unlink(missing_ok=True)
    print('PROGRESS.html OK')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
        sys.exit(str(exc) if type(exc) is ValueError else 'Invalid progress inputs.')
