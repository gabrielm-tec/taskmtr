# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux task controls. Try local operations first. Only the isolated helper runs via Polkit."""
import os
import shlex
import subprocess
import threading
from pathlib import Path
from languages import tr
import stat
import process_ops


def launch(command):
    argv=shlex.split(command)
    if not argv or not argv[0]:
        raise ValueError(tr('Enter a program name.'))
    argv[0]=os.path.expanduser(argv[0])
    child=subprocess.Popen(argv,cwd=Path.home(),start_new_session=True,
                           stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
    threading.Thread(target=child.wait,daemon=True).start()
    return child


def identity(item):
    if not item or item[0]!='pid':
        raise ValueError(tr('Select a process.'))
    return item[1:4]


def targets_for(item,op):
    target=identity(item)
    if op=='tree':
        return process_ops.tree(target)
    process_ops.verify(target)
    return [target]


def explain(exc):
    if isinstance(exc,process_ops.Protected):
        return tr('Protected process or special scheduling policy.')
    if isinstance(exc,process_ops.Partial):
        return tr('Partial change. Updated targets: {count}. Refresh before retrying.').format(count=exc.args[0])
    if isinstance(exc,(FileNotFoundError,ProcessLookupError)):
        return tr('The process has changed.')
    if isinstance(exc,ValueError) and str(exc)=='tree limit':
        return tr('Too many processes in the tree.')
    return str(exc) or tr('Action unavailable')


HELPER=Path('/usr/libexec/taskmtr-task')
POLICY=Path('/usr/share/polkit-1/actions/org.taskmtr.process.policy')


def elevate(op,targets,value):
    for path in (HELPER,POLICY,Path('/usr/bin/pkexec')):
        try:
            attr=path.lstat()
            if attr.st_uid or not stat.S_ISREG(attr.st_mode) or attr.st_mode & 0o022:
                raise ValueError
        except (OSError,ValueError):
            raise RuntimeError(tr('Install the full Task Meter .deb package to authorize this operation.'))
    args=process_ops.arguments(op,targets,value)
    try:
        p=subprocess.run(['/usr/bin/pkexec','--disable-internal-agent',str(HELPER),*args],
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,errors='replace',timeout=150)
    except subprocess.TimeoutExpired:
        raise RuntimeError(tr('Authorization timed out. Check the current state before retrying.'))
    if not p.returncode:
        return
    if p.returncode==3:
        raise process_ops.Protected()
    if p.returncode==4:
        raise ProcessLookupError()
    if p.returncode==5:
        raise process_ops.Partial(p.stdout.strip())
    if p.returncode==6 and p.stdout.strip().isdigit() and int(p.stdout.strip()):
        raise RuntimeError(os.strerror(int(p.stdout.strip())))
    if p.returncode==126:
        raise RuntimeError(tr('Authorization cancelled.'))
    if p.returncode==127:
        raise RuntimeError(tr('Authorization failed. Check the Polkit agent in your desktop session.'))
    raise RuntimeError(tr('The administrative helper rejected the operation.'))


def cpus():
    allowed=set(os.sched_getaffinity(0))
    try:
        raw=Path('/sys/devices/system/cpu/online').read_text().strip()
        for chunk in raw.split(','):
            lo,_,hi=chunk.partition('-')
            allowed.update(range(int(lo),int(hi or lo)+1))
    except (OSError,ValueError):
        pass
    return sorted(allowed)


def inspect(item,operation):
    process_ops.verify(identity(item))
    pid=item[1]
    if operation=='nice':
        return os.getpriority(os.PRIO_PROCESS,pid)
    if operation=='affinity':
        return os.sched_getaffinity(pid)
    if operation=='batch':
        return os.sched_getscheduler(pid)
    raise ValueError(operation)


def apply(item,operation,value):
    return process_ops.execute(operation,[identity(item)],value)
