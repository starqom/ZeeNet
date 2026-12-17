"""Publish an audited Git tree. No shell expansion, force, automatic merge, or host action."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
if __package__:
    from . import team, guard, memory, product_check, zn_checklist as ck, zn_template as template
else:
    import team, guard, memory, product_check, zn_checklist as ck, zn_template as template

DELAY=15


def git(root, *args, index=None, data=b''):
    env=dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_NO_REPLACE_OBJECTS='1')
    if index: env['GIT_INDEX_FILE']=str(index)
    r=subprocess.run(['git','--literal-pathspecs',*args],cwd=root,input=data,
                     capture_output=True,env=env,timeout=60)
    ck.require(r.returncode==0,'Git failed: '+args[0])
    return r.stdout.decode().strip()


def private_index(root, index, parent, names):
    git(root,'read-tree',parent,index=index)
    git(root,'add','--pathspec-from-file=-','--pathspec-file-nul',index=index,
        data=b''.join(n.encode('utf8')+b'\0' for n in names))
    return git(root,'write-tree',index=index)


def verify_tests(root):
    # Unit tests run in an exported copy, without the team's .env, Git or credentials.
    keep={'PATH','SYSTEMROOT','WINDIR','COMSPEC','PATHEXT','TEMP','TMP','TMPDIR','LANG'}
    with tempfile.TemporaryDirectory() as home:
        env={k:v for k,v in os.environ.items() if k.upper() in keep}
        env.update(HOME=home,USERPROFILE=home,PYTHONUTF8='1',GIT_ALLOW_PROTOCOL='file',
                   GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1')
        required='cockpit graph_check guard host phase_control profile progress release roles session team template preflight'.split()
        ck.require(all((root/'tests'/('test_'+n+'.py')).is_file() for n in required),'Test suite missing.')
        runner="""
import sys,unittest
class Results(unittest.TestResult):
    passed=set()
    def addSuccess(self,test):
        self.passed.add(test.__class__.__module__)
        super().addSuccess(test)
result=Results()
suite=unittest.defaultTestLoader.discover('tests')
suite.run(result)
required={'test_'+s for s in sys.argv[1:]}
if not sys.platform.startswith('linux'):
    required.discard('test_host')
sys.exit(0 if result.wasSuccessful() and required<=result.passed else 1)
"""
        result=subprocess.run([sys.executable,'-B','-c',runner,*required],
                              cwd=root,env=env,timeout=180,capture_output=True)
        ck.require(result.returncode==0 and b'Ran 0 tests' not in result.stderr,
                   'Unit tests failed. Run the suite in a disposable copy.')


def frozen_checks(root, tree, index, folder):
    scores=guard.audit(root,tree)
    ck.require(min(scores.values())>=70,'Score below threshold.')
    required={'tools/zn.py','tools/guard.py','tools/team.py','PROGRESS.html',
              'AGENTS.md','opencode.json','.zeenet/state/handoff.json','PROJECT_STATE.json',
              '.zeenet/state/phases.json','.zeenet/state/checklist.json'}
    ck.require(required<=scores.keys() and {n for n in scores if n.startswith('.opencode/agents/')}=={f'.opencode/agents/{r}.md' for r in ck.ROLES},
               'Required sources or roles missing.')
    folder.mkdir()
    git(root,'checkout-index','--all','--prefix='+folder.as_posix()+'/',index=index)
    # One diff instead of starting one Git process per historical report.
    changed=git(root,'diff','--no-renames','--name-only','--diff-filter=MDT','HEAD',tree,
                '--','.zeenet/reports')
    ck.require(changed in ('','.zeenet/reports/LATEST.md'),'Historical reports modified or removed.')
    verify_once(root,tree,folder)


_last_verified=None


def verify_once(root,tree,folder):
    """Reuse only a successful run for identical inputs within this process."""
    global _last_verified
    listing=git(root,'ls-tree','-r','-z',tree)
    derived={'PROGRESS.html','PROJECT_STATE.json','.zeenet/state/handoff.json'}
    inputs=tuple(row for row in listing.split('\0') if row and row.split('\t',1)[1] not in derived)
    key=(root,sys.executable,sys.version,os.environ.get('PATH'),inputs)
    if _last_verified==key:return
    _last_verified=None
    verify_tests(folder)
    product_check.verify(folder)
    _last_verified=key


def work_fingerprint(root,names):
    def item(name):
        raw=guard.read_file(root,name)
        return None if raw is None else hashlib.sha256(raw).hexdigest()
    return {n:item(n) for n in names}


def _local_commit(root,parent,tree,index,receipt):
    # Exclude concurrent index writers. Never rewrite a worktree file.
    lock=root/'.git/index.lock'
    ck.require((root/'.git').is_dir() and (root/'.git').resolve()==root/'.git','Expected standalone clone.')
    rev=git(root,'-c','user.name=ZeeNet Team','-c','user.email=team@example.invalid',
            '-c','commit.gpgsign=false','commit-tree',tree,'-p',parent,'-m','ZeeNet verified checkpoint')
    with lock.open('xb') as f:
        try:
            git(root,'diff','--cached','--quiet',parent,'--')
            ck.require(git(root,'symbolic-ref','HEAD')=='refs/heads/main','Expected main.')
            f.write(index.read_bytes())
            f.flush()
            os.fsync(f.fileno())
            f.close()
            tmp=receipt.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict(parent=parent,tree=tree,revision=rev)),encoding='utf-8')
            os.replace(tmp,receipt)
            git(root,'update-ref','refs/heads/main',rev,parent)
            os.replace(lock, root/'.git/index')
        finally:
            f.close()
            lock.unlink(missing_ok=True)
    return rev


def retry(root):
    receipt=root/'.zeenet/local/pending.json'
    if not receipt.is_file():return False
    ck.require(receipt.resolve()==receipt,'Unsafe receipt path.')
    info=json.loads(receipt.read_text(encoding='utf8'))
    rev=info['revision']
    parent=info['parent']
    head=git(root,'rev-parse','HEAD')
    ck.require(head==rev and git(root,'rev-parse',rev+'^{tree}')==info['tree']
               and git(root,'rev-list','--parents','-n1',rev)==rev+' '+parent,
               'Review interrupted commit before continuing.')
    guard.audit(root,rev)
    remote=team.tip(root)
    if remote!=rev:
        ck.require(remote==parent,'Remote changed. Preserve pending work.')
        team.push(root,parent,rev,allow_unstaged=True)
    receipt.unlink()
    return True


def send(root):
    team.assert_writer(root)
    retry(root)
    parent=git(root,'rev-parse','HEAD')
    ck.require(team.tip(root)==parent,'Remote main differs.')
    git(root,'diff','--cached','--quiet','HEAD','--')
    with ck.lock():
        memory.refresh(write=True)
        names=guard.changes(root)
        if not names:return parent
        guard.score_changes(root,names)
        baseline=work_fingerprint(root,names)
        if any(n.startswith(('web/','.zeenet/template/')) for n in names):
            template.guard(root,required=True,local=True)
        with tempfile.TemporaryDirectory(dir=root/'.zeenet/local') as tmp:
            index=Path(tmp)/'index'
            tree=private_index(root,index,parent,names)
            ck.require(tree!=git(root,'rev-parse','HEAD^{tree}'),'No transferable change.')
            frozen_checks(root,tree,index,Path(tmp)/'verification')
            ck.require(guard.changes(root)==names and baseline==work_fingerprint(root,names),
                       'Changes arrived during checks. Queued for next pass.')
            memory.refresh()
            team.assert_writer(root)
            receipt=root/'.zeenet/local/pending.json'
            rev=_local_commit(root,parent,tree,index,receipt)
    team.push(root,parent,rev,allow_unstaged=True)
    receipt.unlink()
    return rev


class Watch:
    def __init__(self,root):
        self.root=root
        self.last={}
        self.due=None
        self.error=None

    def poll(self):
        names=guard.changes(self.root)
        now=time.monotonic()
        try:
            observed=work_fingerprint(self.root,names)
        except (OSError,ValueError,RuntimeError):
            guard.score_changes(self.root,names)
            raise
        if observed!=self.last:
            diff=[name for name in names if name not in self.last or observed[name]!=self.last[name]]
            self.last=observed
            self.due=now+DELAY
            guard.score_changes(self.root,diff)
        if self.due is None and (self.root/'.zeenet/local/pending.json').exists():
            self.due=now
        if self.due is not None and now>=self.due:
            self.due=now+DELAY
            self.flush()

    def flush(self):
        # Even with no new edits retry an unacknowledged push at end of session.
        rev=send(self.root)
        self.last={}
        self.due=None
        self.error=None
        print('Verified main',rev,flush=True)
        return rev
