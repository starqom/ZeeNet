"""ZeeNet checklist. Python 3.10+, no network or other phase-state writers."""
import argparse, datetime, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
PHASES = '.zeenet/state/phases.json'
STATE = '.zeenet/state/checklist.json'
BASE = '.zeenet/checklist/base.md'
VIEW = 'ZeeNet_Phase_Checklist_FA.md'
SIDES = '.zeenet/reports/'
ROLES = set('zn-conductor zn-context-optimizer zn-analyst zn-product-manager zn-backend zn-frontend zn-frontend-qa zn-api-qa zn-devops zn-governance'.split())
LEGACY = {
    ".zeenet/reports/CK-P0-01-R01.json": "d01636299fb2d8c5974d7e8cf456db6d3490cd5ee0205fe109600ce6ac79a400",
    ".zeenet/reports/CK-P0-04-R01.json": "e91d9da97a48d3ade29719a3a10d00a12a4cfa3e1bbb07c2d1b4dfd1c2b24228",
    ".zeenet/reports/CK-P0-05-R01.json": "13eb444e9d4c06e0da7101da404f17ddac3fee501ee6ffe8db40bda8e04c74e2",
    ".zeenet/reports/CK-P0-07-R01.json": "ac6bb914df19aaf737d066d95691e71813172c7a267159b35206f07d84639c66",
    ".zeenet/reports/CK-P0-08-R01.json": "7086b3072a1c0f9b24221dae7b98ed6753d15afdb19b7b958ab734e277dc89d9",
    ".zeenet/reports/CK-P0-09-R01.json": "a2f4f35297cf89d9ccb16adc0b62da3255c38985d6dbb3b87aa276b808a28273",
    ".zeenet/reports/CK-P0-11-R01.json": "c22bd95f88ca44518647c756bbc0c5a639b2fa8f6354987da34056229f5ef547",
    ".zeenet/reports/CK-P0-17-R01.json": "38a45e1d8ae37e79438f58e0342dafff49a969b8565b78a65df321b2b4685e80"
}
LINE = re.compile(r'^- \[ \] `(P\d+-\d\d)`', re.M)
BLOCKS = {'remote','host','access','decision','tests','report','tool','review','dependency','source','conflict'}
LIVE = {'P0-05':'github-repo','P0-06':'handoff','P0-12':'cpanel-ftps','P0-13':'test-release',
        'P0-14':'test-deployment','P0-15':'live-health','P0-16':'live-rollback','P0-18':'handoff'}
def require(condition, reason):
    if not condition: raise ValueError(reason)
def rel(name):
    p=ROOT/name
    require(p.resolve()==p and p.is_relative_to(ROOT) and '..' not in p.parts,'unsafe path')
    return p
def read(name): return rel(name).read_text(encoding='utf-8-sig')
def data(name): return json.loads(read(name))
def digest(name):
    # Text evidence is portable across checkouts with different line endings.
    s=read(name)
    require(bool(s.strip()),'empty evidence')
    return hashlib.sha256(s.encode('utf-8')).hexdigest()
def write(name,s):
    p=rel(name)
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.zn-view-',dir=p.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8',newline='\n') as f:f.write(s)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def asjson(obj):return json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+'\n'
@contextmanager
def lock():
    p=rel('.zeenet/local/checklist.lock')
    p.parent.mkdir(parents=True,exist_ok=True)
    try: f=p.open('x')
    except FileExistsError:raise ValueError('checklist busy, check for another writer')
    try:yield
    finally:f.close();p.unlink()
def phase():
    settings=data(PHASES)
    rows=settings['phases']
    require([p['id'] for p in rows]==['P'+str(i) for i in range(12)],'phase order')
    ss=[x['status'] for x in rows]
    if ss==['done']*12:return 'COMPLETE'
    if 'awaiting_start' in settings:
        next_index=ss.count('done')
        require(1<next_index<12 and ss==['done']*next_index+['pending']*(12-next_index)
                and settings['awaiting_start']==rows[next_index]['id'],'invalid handoff state')
        return 'WAITING'
    i=ss.index('active') if 'active' in ss else -1
    require(i>=0 and ss==['done']*i+['active']+['pending']*(11-i),'inconsistent phase status')
    return rows[i]['id']
def catalog():
    ids=LINE.findall(read(BASE))
    expected=[f'P{i}-{j:02}' for i,n in enumerate([18,14,10,9,7,9,12,11,6,6,9,7]) for j in range(1,n+1)]
    require(ids==expected,'invalid checklist template')
    return ids
def evidence_name(n):
    require(isinstance(n,str) and re.fullmatch(r'\.zeenet/reports/[A-Za-z0-9][A-Za-z0-9_-]{1,125}\.(?:json|txt|md)',n)
            and Path(n).stem.lower()!='latest','use a fixed text report under .zeenet/reports/')
    require(rel(n).is_file() and rel(n).stat().st_size<=4_000_000,'missing/large evidence')
    return n
def proof(tid,name):
    n=evidence_name(name)
    require(n.endswith('.json'),'receipt must be json')
    obj=data(n)
    require(set(obj)=={'items'} and type(obj['items']) is dict,'receipt must contain items')
    r=obj['items'][tid]
    require(set(r)==set('actor trace reviewer review_trace work review revision scope facts'.split()),'wrong receipt fields')
    historical=LEGACY.get(n)==digest(n)
    reviewers={'zn-governance','zn-product-manager','zn-frontend-qa','zn-api-qa'}
    require(r['actor']!=r['reviewer'] and (historical or
            (r['actor'] in ROLES and r['reviewer'] in reviewers)), 'independent review required')
    require(all(re.fullmatch(r'[A-Za-z0-9._-]{5,128}',r[k]) for k in ('trace','review_trace')) and r['trace']!=r['review_trace'],'different task references required')
    require(re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',r['revision']),'full work commit required')
    g=subprocess.run(['git','merge-base','--is-ancestor',r['revision'],'HEAD'],cwd=ROOT,capture_output=True,timeout=20)
    require(g.returncode==0,'work revision not in local history')
    a,b=evidence_name(r['work']),evidence_name(r['review'])
    require(len({n,a,b})==3 and digest(a)!=digest(b),'different work and review reports required')
    require(all(tid in read(v) for v in (a,b)) and r['actor'] in read(a) and r['reviewer'] in read(b),'task and roles must appear in reports')
    require(re.search(r'^PASS '+re.escape(tid)+r'\s*$', read(b),re.M),'missing independent PASS for this task')
    require(r['scope']==LIVE.get(tid,'project') and isinstance(r['facts'],dict),'wrong evidence scope')
    facts=r['facts']
    if tid in LIVE:
        require(facts.get('real') is True,'simulation cannot close this item')
    if tid=='P0-05':
        require(facts.get('repo')=='starqom/ZeeNet' and str(facts.get('repo_id'))=='1499613882'
                and facts.get('visibility') in {'private','public'} and facts.get('branch')=='main'
                and facts.get('push') is True and facts.get('same_target') is True
                and facts.get('remote_sha')==r['revision'],'approved GitHub main and matching evidence required')
    if tid in ('P0-06','P0-18'):require(facts.get('two_devices') is True and facts.get('same_revision') is True,'real two-device handoff required')
    if tid=='P0-12':require(all(facts.get(k) is True for k in ('ftps','cron','passenger','postgres')),'host checks required')
    if tid in ('P0-13','P0-14','P0-15','P0-16'):
        v=facts.get('version','')
        require(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{2,100}',v) and v.lower() not in {'none','null','unknown','test'},'real deployed version required')
        require(v in read(a),'version missing in report')
    if tid=='P0-14':require(facts.get('backup_verified') is True,'backup check required')
    if tid=='P0-15':
        s=facts.get('seconds')
        require(type(s) in (float,int) and 0<s<=180 and facts.get('healthy') is True and facts.get('observed')==v,'external exact health within 180s required')
    if tid=='P0-16':
        require(facts.get('restored')==v and facts.get('healthy') is True and facts.get('failed_version') and facts['failed_version']!=v,'previous release health required')
    if tid in ('P1-02','P1-03','P1-04'):
        require(facts.get('graph_sha256')==digest('.zeenet/reports/Graphify.json'),'invalid Graphify evidence')
    if tid=='P1-14':
        require(facts.get('real') is True and facts.get('version') and facts.get('version')==facts.get('observed')
                and facts['version'] in read(a), 'real P1 dashboard release required')
    return {f:digest(f) for f in (n,a,b)}
def load():
    s=data(STATE)
    require(set(s)=={'format','rows'} and s['format']==1 and type(s['rows']) is dict,'invalid state format')
    ids=catalog()
    for k,r in s['rows'].items():
        require(k in ids and r['s'] in ('work','block','ok') and isinstance(r.get('at'),str),'invalid item')
        if r['s']=='block':require(r.get('reason') in BLOCKS,'unknown blocker')
    return s
def markdown(rows):
    return LINE.sub(lambda m:m[0].replace('[ ]','[x]') if rows.get(m[1],{}).get('s')=='ok' else m[0],read(BASE))
def check(s,match=True):
    phase()
    rows=s['rows']
    for completed in data(PHASES)['phases']:
        if completed['status']!='done':continue
        report=evidence_name(completed.get('evidence'))
        require(digest(report)==completed.get('evidence_sha256'),'changed final phase evidence')
        required=[k for k in catalog() if k.startswith(completed['id']+'-')]
        require(required and all(rows.get(k,{}).get('s')=='ok' for k in required),
                'missing previously accepted item')
    if match:require(read(VIEW)==markdown(rows),'view differs: inspect changes before render')
    for k,r in rows.items():
        if r['s']=='ok':require(r.get('hashes')==proof(k,r['receipt']),'stale evidence '+k)
def tracker(rows):
    d={}
    for k,r in rows.items():
        d[k]={'s':r['s'],'n':r.get('receipt') or r.get('reason') or 'work'}
    return {'format':'ZeeNet-4.1-checklist-v1','rows':d}
def run(args):
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['status','check','gate','work','block','reopen','apply','render','export'])
    p.add_argument('item',nargs='?')
    p.add_argument('arg',nargs='?')
    a=p.parse_args(args)
    cmd,k=a.action,a.item
    ph=phase()
    ids=catalog()
    active=[x for x in ids if x.startswith(ph+'-')]
    if cmd in ('work','block','apply','reopen','render','export'):
        with lock():
            require(ph==phase(),'phase changed. Refresh first')
            s=load()
            rows=s['rows']
            if cmd=='export':
                check(s)
                write('.zeenet/local/ZeeNet_Progress.json',asjson(tracker(rows)))
                if __package__:from . import progress
                else:import progress
                write('.zeenet/local/ZeeNet_Team.html',progress.render(ROOT))
                print('OK local dashboard')
                return
            if cmd=='render':
                check(s,False);write(VIEW,markdown(rows));print('OK view');return
            require(k in active,'only active phase rows may change')
            require(read(VIEW)==markdown(rows),'manual view changes detected, review before render')
            require(cmd=='reopen' or rows.get(k,{}).get('s')!='ok','reopen first')
            now=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
            r={'at':now,'s':'work'}
            if cmd=='block':
                require(a.arg in BLOCKS,'choose a listed blocker')
                r.update(s='block',reason=a.arg)
            if cmd=='apply':
                hashes=proof(k,a.arg)
                r.update(s='ok',receipt=a.arg,hashes=hashes)
            if cmd=='reopen':rows.pop(k,None)
            else:rows[k]=r
            write(STATE,asjson(s))
            write(VIEW,markdown(rows))
            write('.zeenet/local/ZeeNet_Progress.json',asjson(tracker(rows)))
            print('recorded',k,cmd)
        return
    s=load();rows=s['rows']
    if cmd!='status':check(s)
    missing=[i for i in active if rows.get(i,{}).get('s')!='ok']
    print('active',ph,'recorded',len(active)-len(missing),'of',len(active),'(status alone does not verify evidence)')
    for i in active:print(i,rows.get(i,{}).get('s','todo'),rows.get(i,{}).get('reason',''))
    if cmd=='gate':
        require(k==ph and len(active)>0 and not missing,'wrong phase or incomplete rows')
        print('Checklist gate only. No phase changed. Existing zn evidence gate still required.')
    elif cmd=='check': print('Integrity OK, not phase acceptance.')
if __name__=='__main__':
    try:
        if sys.argv[1:2] and sys.argv[1] in ('work','block','apply','render','reopen'):
            raise ValueError('Use tools/zn.py checklist inside a writer session.')
        run(sys.argv[1:])
    except ValueError as exc:
        print('BLOCKED:',str(exc) if type(exc)==ValueError and len(str(exc))<115 and 'codec' not in str(exc) else 'invalid input');sys.exit(1)
    except (OSError,TypeError,KeyError,AttributeError,subprocess.SubprocessError) as exc:
        print('BLOCKED: input, report or tool missing/invalid',type(exc).__name__);sys.exit(1)
