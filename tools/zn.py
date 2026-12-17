"""One entry point for ZeeNet shifts. Python >= 3.10, full Git clone."""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time
import webbrowser
if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import cockpit, guard, memory, phase_control, publish, release, team, zn_checklist as ck

ROOT=ck.ROOT
LOCAL='.zeenet/local/'
CLIENTS=('opencode','claude','codex','terminal')
PROMPT='Read AGENTS.md and .zeenet/prompts/RESUME.md. Verify the writer session before editing. Report in Persian.'
APPROVAL=LOCAL+'approval.json'


def sha():
    return publish.git(ROOT,'rev-parse','HEAD')


def identity():
    nonce=os.getenv('ZN_SESSION','')
    ck.require(len(nonce)==64 and hmac.compare_digest(
        hashlib.sha256(nonce.encode()).hexdigest(),ck.read(LOCAL+'session')),
        'Viewer only. Start a verified shift.')
    team.assert_writer(ROOT)
    return 'writer-'+hashlib.sha256(nonce.encode()).hexdigest()[:10]


def show():
    s=memory.refresh()
    p=s['progress']
    print(s['active'],p['accepted'],'/',p['total'],p['percent'],'%',flush=True)
    print(s['last_handoff']['next'][:180],flush=True)


def view():
    show()
    print('READ ONLY',flush=True)
    webbrowser.open(ck.rel('PROGRESS.html').as_uri())


def command(tool,desktop=False):
    if tool=='terminal':
        return ['cmd.exe','/d'] if os.name=='nt' else ['/bin/sh','-i']
    binary=shutil.which(tool)
    ck.require(binary,'Client missing from PATH.')
    if desktop:
        ck.require(tool=='opencode','Desktop requires OpenCode.')
        info=subprocess.run([binary,'serve','--help'],capture_output=True,timeout=20,check=True)
        flags=info.stdout+info.stderr
        ck.require(b'--hostname' in flags and b'--port' in flags,'OpenCode serve unavailable.')
        return [binary,'serve','--hostname','127.0.0.1','--port','4096']
    if tool=='opencode':
        helptext=subprocess.run([binary,'--help'],capture_output=True,timeout=20,check=True)
        flags=helptext.stdout+helptext.stderr
        ck.require(b'--standalone' in flags,'Standalone OpenCode required to inherit this shift.')
        cmd=[binary,'--standalone']
        if b'--agent' in flags:cmd+=['--agent','zn-conductor']
        first=ck.phase()=='P0' and ck.load()['rows'].get('P0-12',{}).get('s')!='ok'
        prompt='Verify writer. First task: follow .zeenet/prompts/HOST.md for P0-12. Persian, concise.' if first else PROMPT
        if b'--prompt' in flags:cmd+=['--prompt',prompt]
        else:print('OpenCode:', '/zn-connect' if first else '/zn-resume',flush=True)
        return cmd
    return [binary,PROMPT]


def approval(path,revision,package):
    ck.require(Path(path).absolute()==ck.rel(APPROVAL),'Use a local approval file.')
    item=guard.strict_json(ck.read(APPROVAL))
    ck.require(item==dict(environment='test',revision=revision,
              sha256=hashlib.sha256(package.read_bytes()).hexdigest(),
              reviews=['zn-product-manager','zn-governance','zn-frontend-qa']),
              'Release approval does not match this build.')


def host_check():
    import http.client
    identity()
    ck.require(os.getenv('ZN_CLIENT')=='opencode' and ck.phase()=='P0','OpenCode P0 only.')
    stage='local test profile'
    try:
        cfg=release._config(ROOT)
        stage='FTPS'
        with release._connect(cfg) as ftp:
            ftp.voidcmd('NOOP')
        stage='HTTPS'
        conn=http.client.HTTPSConnection(release.wire.endpoint(cfg['ZN_HEALTH_URL']),timeout=8)
        try:
            conn.request('GET','/api/health/',headers={'Cache-Control':'no-store'})
            status=conn.getresponse().status
        finally:
            conn.close()
        print('FTPS connected, HTTPS',status,'- readiness and release health unverified.')
    except Exception:
        raise ValueError('Host preflight blocked at '+stage+'. No upload.') from None


def deploy(package,receipt,*,via_opencode=False):
    identity()
    rev=sha()
    client='opencode' if via_opencode else 'terminal'
    ck.require(ck.phase()=='P0' and os.getenv('ZN_CLIENT')==client,'Wrong release session.')
    if via_opencode:
        ck.require(ck.load()['rows'].get('P0-12',{}).get('s')=='ok','P0-12 evidence required.')
    ck.require(team.tip(ROOT)==rev,'Remote differs.')
    memory.refresh()
    guard.audit(ROOT,rev)
    original=release.build(ROOT,rev)
    if not via_opencode:ck.require(Path(package).absolute()==original,'Package path mismatch.')
    approval(receipt,rev,original)
    identity()
    done=ck.rel(LOCAL+'used-'+secrets.token_hex(8)+'.json')
    os.replace(ck.rel(APPROVAL),done)
    version=release.deploy(ROOT,rev,original)
    ck.write(LOCAL+'live.json',json.dumps(dict(verified=True,version=version)))
    print(version)


def handle(child,tool,desktop=False):
    def event(kind):
        cockpit.render_local(ROOT,tool,kind)
    event('start')
    watcher=publish.Watch(ROOT)
    last=time.monotonic()
    flush=ck.rel(LOCAL+'flush')
    start=sha()
    previous=ck.digest(memory.HANDOFF)
    stopped=False
    while child.poll() is None:
        try:
            if time.monotonic()-last>=45:
                team.renew(ROOT)
                last=time.monotonic()
            old=watcher.last
            if flush.exists():
                flush.unlink()
                watcher.flush()
                event('note' if ck.digest(memory.HANDOFF)!=previous else 'change')
            else:
                watcher.poll()
                if watcher.last!=old:event('change')
            time.sleep(1)
        except KeyboardInterrupt:
            stopped=True
            if child.poll() is None:
                child.terminate()
            break
        except (ValueError,OSError,subprocess.SubprocessError) as exc:
            if time.monotonic()-last>=45:
                child.terminate()
                child.wait(timeout=10)
                raise ValueError('Heartbeat lost. Preserve work and recover.') from None
            if watcher.error!=str(exc):
                event('blocked')
                print('Publish pending. Run check and inspect local changes.',flush=True)
            watcher.error=str(exc)
            time.sleep(3)
    result=child.wait(timeout=20)
    if desktop and stopped:result=0
    try:
        team.renew(ROOT)
        missing=(sha()!=start or bool(guard.changes(ROOT))) and ck.digest(memory.HANDOFF)==previous
        if missing:
            with ck.lock():
                memory.note('launcher','launcher',sha(),'نشست با تغییر و بدون گزارش صریح پایان یافت.',
                            'اختلاف این نسخه و آخرین تحویل معتبر را پیش از ادامه بررسی کنید.',
                            'نتیجهٔ تست مرحله ثبت نشده است.','گزارش تکمیلی نویسنده لازم است.')
        end=watcher.flush()
        ck.require(not guard.changes(ROOT) and sha()==end==team.tip(ROOT),'Final synchronization incomplete.')
        ck.require(not missing,'Changes saved. Explicit handoff missing.')
        event('blocked' if result else 'finish')
    except Exception:
        event('blocked')
        raise
    finally:
        flush.unlink(missing_ok=True)
    return result


def start(tool,recover,desktop=False):
    ck.require(not desktop or tool=='opencode','Desktop requires OpenCode.')
    restart=os.environ.pop('ZN_RESTART','')
    if restart:
        ck.require(hmac.compare_digest(ck.read(LOCAL+'restart'),hashlib.sha256(restart.encode()).hexdigest()),
                   'Restart mismatch.')
        ck.rel(LOCAL+'restart').unlink()
        return launch(tool,desktop=True) if desktop else launch(tool)
    before=sha()
    if not team.acquire(ROOT,recover=recover):
        team.sync(ROOT)
        view()
        return 0
    session=ck.rel(LOCAL+'session')
    try:
        if before!=sha():
            # Re-import updated launch code after fast-forward, under this same lease.
            nonce=secrets.token_hex(32)
            ck.write(LOCAL+'restart',hashlib.sha256(nonce.encode()).hexdigest())
            return subprocess.call([sys.executable,'-B','tools/zn.py','start','--tool',tool]+(['--desktop'] if desktop else []),cwd=ROOT,
                 env={**os.environ,'ZN_RESTART':nonce})
        return launch(tool,desktop=True) if desktop else launch(tool)
    finally:
        session.unlink(missing_ok=True)
        team.release(ROOT)
        print('Writer lease released.',flush=True)


def launch(tool,desktop=False):
    team.assert_writer(ROOT)
    publish.retry(ROOT)
    show()
    nonce=secrets.token_hex(32)
    ck.write(LOCAL+'session',hashlib.sha256(nonce.encode()).hexdigest())
    env={**os.environ,'ZN_SESSION':nonce,'ZN_CLIENT':tool,'PYTHONUTF8':'1'}
    args=command(tool,desktop=True) if desktop else command(tool)
    if desktop:
        # One ephemeral password per dedicated loopback server. Never persisted by ZeeNet.
        pw=secrets.token_hex(24)
        env.update(OPENCODE_PASSWORD=pw,OPENCODE_SERVER_PASSWORD=pw,
                   OPENCODE_SERVER_USERNAME='opencode')
        print('Desktop server: http://127.0.0.1:4096',flush=True)
        print('Username: opencode; local password: '+pw,flush=True)
        print('Keep this window open. Do not share the password or terminal output.',flush=True)
    child=subprocess.Popen(args,cwd=ROOT,env=env)
    try:
        return handle(child,tool,desktop=True) if desktop else handle(child,tool)
    finally:
        if child.poll() is None:
            child.terminate()


def main(args):
    os.chdir(ROOT)
    if args[:1]==['checklist']:
        ck.require(len(args)>1,'Checklist operation missing.')
        if args[1] not in ('status','check','gate','export'):
            identity()
            ck.run(args[1:])
            with ck.lock():memory.refresh(True)
            ck.write(LOCAL+'flush','1')
        else:ck.run(args[1:])
        return
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='cmd',required=True)
    for name in ('brief','status','check','view','sync','whoami','release','doctor','host-check','host-release'):
        sub.add_parser(name)
    st=sub.add_parser('start')
    st.add_argument('--tool',choices=CLIENTS,default='opencode')
    st.add_argument('--desktop',action='store_true',help='Dedicated local server for OpenCode Desktop')
    st.add_argument('--recover',action='store_true')
    n=sub.add_parser('note')
    for key in ('summary','next','tests','blockers'):
        n.add_argument('--'+key,required=True)
    ph=sub.add_parser('phase')
    ph.add_argument('action',choices=['done'])
    ph.add_argument('phase_id')
    ph.add_argument('--evidence',required=True)
    dp=sub.add_parser('deploy')
    dp.add_argument('--package',required=True)
    dp.add_argument('--approval',required=True)
    a=p.parse_args(args)
    if a.cmd=='brief':print(json.dumps(memory.brief(),ensure_ascii=False,separators=(',',':')))
    elif a.cmd=='status':show()
    elif a.cmd=='view':view()
    elif a.cmd=='check':
        show()
        scores=guard.audit(ROOT,'HEAD')
        guard.score_changes(ROOT,guard.changes(ROOT))
        print('Checked HEAD files',len(scores),'minimum score',min(scores.values()))
    elif a.cmd=='doctor':
        for name in ('git','gh','node','pnpm','opencode','graphify'):
            print(name,'found' if shutil.which(name) else 'missing')
        print('Python',sys.version.split()[0], 'venv',sys.prefix!=sys.base_prefix,flush=True)
        show()
        print('Remote',team.tip(ROOT))
    elif a.cmd=='sync':
        print(team.sync(ROOT))
        show()
    elif a.cmd=='whoami':print(identity())
    elif a.cmd=='start':return start(a.tool,a.recover,desktop=a.desktop)
    elif a.cmd=='note':
        actor=identity()
        with ck.lock():
            changed=memory.note(actor,os.environ.get('ZN_CLIENT','terminal'),sha(),a.summary,a.next,a.tests,a.blockers)
        if changed:ck.write(LOCAL+'flush','1')
    elif a.cmd=='phase':
        identity()
        print(phase_control.change(a.action,a.phase_id,a.evidence))
        with ck.lock():memory.refresh(True)
        ck.write(LOCAL+'flush','1')
    elif a.cmd=='release':
        memory.refresh()
        rev=sha()
        guard.audit(ROOT,rev)
        path=release.build(ROOT,rev)
        print(path,hashlib.sha256(path.read_bytes()).hexdigest())
    elif a.cmd=='host-check':host_check()
    elif a.cmd=='host-release':deploy(None,APPROVAL,via_opencode=True)
    elif a.cmd=='deploy':deploy(a.package,a.approval)


if __name__=='__main__':
    try:
        if sys.stdout.isatty() is False:sys.stdout.reconfigure(encoding='utf-8')
        sys.exit(main(sys.argv[1:]))
    except (OSError,ValueError,TypeError,KeyError,AttributeError,RuntimeError,subprocess.SubprocessError) as exc:
        message=str(exc) if type(exc) in (ValueError,release.ProfileError) and len(str(exc))<115 else type(exc).__name__
        print('BLOCKED',message,file=sys.stderr)
        sys.exit(1)
