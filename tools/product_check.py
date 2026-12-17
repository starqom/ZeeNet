"""Preflight for a disposable source export. No project installation during P0.

Use only a reviewed, isolated build machine. The environment restricts accidental
inheritance of credentials. It is not a security sandbox for untrusted code.
"""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile


def run(folder, command, env):
    try:
        p=subprocess.run(command,cwd=folder,env=env,stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=240)
    except (OSError,subprocess.SubprocessError):
        return False
    return p.returncode==0


def verify(root):
    root=Path(root)
    web,back=root/'web',root/'backend'
    if not web.exists() and not back.exists():return
    if (root/'.git').exists() or (root/'.env').exists():
        raise ValueError('Product checks need a disposable export.')
    def step(folder,label,*cmd):
        if not run(folder,cmd,env):
            raise ValueError('Product check failed: '+label)
    keep={'PATH','SYSTEMROOT','WINDIR','COMSPEC','PATHEXT','TEMP','TMP','TMPDIR','LANG'}
    with tempfile.TemporaryDirectory() as home:
        env={k:v for k,v in os.environ.items() if k.upper() in keep}
        env.update(HOME=home,USERPROFILE=home,PYTHONUTF8='1',CI='1',
                   PIP_CONFIG_FILE=os.devnull,ZN_TARGET='test',PYTHONDONTWRITEBYTECODE='1')
        if web.exists():
            if not all((web/n).is_file() for n in ('pnpm-lock.yaml','package.json','tsconfig.json')):
                raise ValueError('Web manifest, lock and types are required.')
            pm=shutil.which('pnpm')
            if not pm:raise ValueError('Missing pnpm.')
            step(web,'web install',pm,'install','--frozen-lockfile','--ignore-scripts')
            step(web,'typecheck',pm,'exec','tsc','-b')
            step(web,'lint',pm,'exec','eslint','.')
            step(web,'build',pm,'exec','vite','build')
            if not (web/'dist/index.html').is_file():raise ValueError('Missing web build.')
        if back.exists():
            if not all((back/n).is_file() for n in ('requirements.txt','manage.py')):
                raise ValueError('Backend manifest and entry point are required.')
            venv=Path(home)/'venv'
            python=str(venv/('Scripts/python.exe' if os.name=='nt' else 'bin/python'))
            step(back,'venv',sys.executable,'-m','venv',str(venv))
            step(back,'backend install',python,'-m','pip','install','--require-hashes',
                 '--only-binary=:all:','-r','requirements.txt')
            step(back,'dependency consistency',python,'-m','pip','check')
            # No install-success cache. A migration-only change must run these too.
            step(back,'Django checks',python,'manage.py','check')
            step(back,'migration drift',python,'manage.py','makemigrations','--check','--dry-run')
            step(back,'backend tests',python,'manage.py','test','--noinput')
