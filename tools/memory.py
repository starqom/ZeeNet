"""One authoritative record per handoff. No network or AI credentials."""
from datetime import datetime, timezone
from pathlib import Path
import json
import re
if __package__:
    from . import zn_checklist as ck, progress, guard
else:
    import zn_checklist as ck, progress, guard

HANDOFF = '.zeenet/state/handoff.json'


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def save(name, value):
    if not ck.rel(name).exists() or ck.read(name) != value:
        ck.write(name, value)


def refresh(write=False):
    ph = ck.phase()
    state = ck.load()
    ck.check(state)
    ids = ck.catalog()
    hand = ck.data(HANDOFF)
    ck.require(set(hand)==set('actor tool at revision summary next tests blockers'.split())
               and all(isinstance(v,str) and v.strip() and len(v)<=1200 for v in hand.values())
               and re.fullmatch('[a-f0-9]{40}',hand['revision']), 'Invalid handoff record')
    ck.require(datetime.fromisoformat(hand['at']).tzinfo is not None, 'Expected timezone')
    rows=state['rows']
    def counts(keys):
        done=sum(rows.get(k,{}).get('s')=='ok' for k in keys)
        return dict(total=len(keys),accepted=done,percent=round(100*done/len(keys),2))
    by_phase={f'P{i}':counts([k for k in ids if k.startswith(f'P{i}-')]) for i in range(12)}
    pending=[k for k in ids if k.startswith(ph+'-') and rows.get(k,{}).get('s','todo') in ('work','todo')]
    pending.sort(key=lambda k: rows.get(k,{}).get('s')!='work')
    blocked={k:v['reason'] for k,v in rows.items() if v['s']=='block'}
    overall=dict(active=ph,progress=counts(ids),phases=by_phase,open=pending,
                 blocked=blocked,last_handoff=hand)
    files={
        'PROJECT_STATE.json':ck.asjson(overall),
        'HANDOFF.md':f"""# تحویل آخرین نوبت

{hand['at']} · {hand['actor']} · {hand['tool']}

نسخهٔ مبنای بررسی `{hand['revision']}`

{hand['summary']}

## آزمون‌ها

{hand['tests']}

## اقدام بعدی

{hand['next']}
""",
        'NEXT_TASK.md':f"# ادامهٔ {ph}\n\n{hand['next']}\n\nردیف‌های باز و در حال کار به ترتیب اولویت\n\n"+'، '.join(pending or ['نیازمند بررسی شواهد'])+'\n',
        'BLOCKERS.md':'# موارد مسدود\n\n'+hand['blockers']+'\n\n'+''.join(f'- {k} — {v}\n' for k,v in sorted(blocked.items())),
        'PROGRESS.html':progress.render(ck.ROOT),
    }
    for path, data in files.items():
        if write: save(path,data)
        else: ck.require(ck.read(path)==data,'Refresh generated file '+path)
    return overall


def note(actor, tool, revision, summary, next_task, tests, blockers):
    rec=dict(actor=actor,tool=tool,revision=revision,at=utc(),summary=summary,
             next=next_task,tests=tests,blockers=blockers)
    for v in rec.values():
        ck.require(isinstance(v,str) and 0<len(v.strip())<=1200 and not re.search(r'[\r\n\x00<>]',v),
                   'Use one short plain-text line for each handoff field.')
        guard.no_secrets(v)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')
    name=f'.zeenet/reports/NOTE-{stamp}.json'
    ck.require(not ck.rel(name).exists(), 'Duplicate note')
    ck.write(name,ck.asjson(rec))
    ck.write(HANDOFF,ck.asjson(rec))
    old=ck.read('CHANGELOG.md') if ck.rel('CHANGELOG.md').exists() else '# سابقهٔ تحویل\n'
    ck.write('CHANGELOG.md', old+f"\n- [{stamp}]({name}) · {actor} · {summary}\n")
    refresh(True)
