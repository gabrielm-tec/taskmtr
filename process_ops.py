#!/usr/bin/python3 -IS
# SPDX-License-Identifier: GPL-3.0-or-later
"""Task Meter's process primitives. Also installed as an isolated, root-owned helper.
Only standard library imports. No shell, file arguments, plugins or config files.
The normal GUI calls execute() without changing credentials first.
"""
import os
import signal
import sys
from pathlib import Path

PROTECTED=frozenset(('systemd','init','kthreadd','systemd-logind','systemd-udevd',
    'systemd-journal','dbus-daemon','dbus-broker','polkitd','xfce-polkit','xfce4-session',
    'xfwm4','gnome-shell','gnome-session-b','kwin_wayland','kwin_x11','plasmashell',
    'ksmserver','mate-session','marco','cinnamon','cinnamon-sessio','lxqt-session',
    'sway','Hyprland','cosmic-comp','polkit-gnome-au','polkit-kde-auth','mate-polkit',
    'Xorg','Xwayland','lightdm','gdm','sddm','sshd','sshd-session','xrdp',
    'xrdp-sesman','xrdp-sesexec','NetworkManager','systemd-resolve','systemd-network'))
OPS=('term','kill','tree','nice','affinity','batch')
LIMIT=1024


class Protected(ValueError):
    pass


class Partial(RuntimeError):
    pass


def status(path):
    raw=(path/'stat').read_bytes()
    end=raw.rindex(b')')
    parts=raw[end+2:].split()
    return (int(parts[19]),path.stat().st_uid,int(parts[1]),
            raw[raw.index(b'(')+1:end].decode(errors='replace'),int(parts[6]))


def blocked(pid,name):
    return pid<=1 or pid==os.getpid() or name in PROTECTED or name[:15] in PROTECTED


def verify(target):
    pid,start,uid=target
    if blocked(pid,''):
        raise Protected()
    path=Path('/proc')/str(pid)
    birth,owner,parent,name,flags=status(path)
    if (birth,owner)!=(start,uid):
        raise ProcessLookupError()
    # Thread names can differ from the executable. Check both when permitted.
    try:
        executable=Path(os.readlink(path/'exe')).name.removesuffix(' (deleted)')
    except OSError:
        executable=''
    if blocked(pid,executable) or blocked(pid,name) or flags & 0x00200000:  # Linux PF_KTHREAD
        raise Protected()
    return path,parent


def tree(root):
    """Snapshot visible descendants in parent-first order for confirmation."""
    verify(root)
    children={}
    for entry in Path('/proc').iterdir():
        if not entry.name.isdigit():
            continue
        try:
            birth,uid,parent,_,_=status(entry)
        except (OSError,ValueError,IndexError):
            continue
        children.setdefault(parent,[]).append((int(entry.name),birth,uid))
    result=[root]
    seen={root[0]}
    for target in result:
        for child in children.get(target[0],()):
            if child[0] in seen or len(result)>=LIMIT:
                raise ValueError('tree limit')
            verify(child)
            result.append(child)
            seen.add(child[0])
    return result


def send(op,targets):
    handles=[]
    done=0
    try:
        seen=set()
        for target in targets:
            pid=target[0]
            if pid in seen:
                raise ValueError('duplicate')
            fd=os.pidfd_open(pid)
            handles.append((fd,target))
            _,parent=verify(target)
            if seen and parent not in seen:
                raise ProcessLookupError()
            # Check permission on every pinned task before sending any signals.
            signal.pidfd_send_signal(fd,0)
            seen.add(pid)
        sig=signal.SIGKILL if op=='kill' else signal.SIGTERM
        for fd,target in reversed(handles):
            try:
                _,parent=verify(target)
                if target!=targets[0] and parent not in seen:
                    raise ProcessLookupError()
                signal.pidfd_send_signal(fd,sig)
                done+=1
            except (OSError,ValueError,IndexError) as exc:
                if done:
                    raise Partial(done) from exc
                raise
    finally:
        for fd,_ in handles:
            os.close(fd)
    return done


def schedule(target,op,value):
    root,_=verify(target)
    tasks=[]
    for path in (root/'task').iterdir():
        try:
            tid=int(path.name)
            birth,uid,_,_,_=status(path)
            if os.sched_getscheduler(tid) not in (os.SCHED_OTHER,os.SCHED_BATCH):
                raise Protected()
            tasks.append((tid,path,birth,uid))
        except (FileNotFoundError,ProcessLookupError):
            continue
    if not tasks:
        raise ProcessLookupError()
    done=0
    for tid,path,birth,uid in tasks:
        try:
            verify(target)
            if uid!=target[2] or status(path)[:2]!=(birth,uid):
                raise ProcessLookupError()
            if os.sched_getscheduler(tid) not in (os.SCHED_OTHER,os.SCHED_BATCH):
                raise Protected()
            if op=='nice':
                os.setpriority(os.PRIO_PROCESS,tid,value)
            elif op=='affinity':
                os.sched_setaffinity(tid,value)
                if os.sched_getaffinity(tid)!=value:
                    raise Partial(done+1)
            elif op=='batch':
                os.sched_setscheduler(tid,os.SCHED_BATCH if value else os.SCHED_OTHER,os.sched_param(0))
            done+=1
        except (OSError,ValueError,IndexError) as exc:
            if done:
                raise Partial(done) from exc
            raise
    return done


def execute(op,targets,value=None):
    if op not in OPS or not 1<=len(targets)<=LIMIT or (op!='tree' and len(targets)!=1):
        raise ValueError('operation')
    if any(len(t)!=3 or any(type(n)!=int or n<0 for n in t) or t[0]>4194304 for t in targets):
        raise ValueError('target')
    if op in ('term','kill','tree'):
        if value is not None:
            raise ValueError('signal')
        return send(op,targets)
    if op=='nice' and (type(value)!=int or not -20<=value<=19):
        raise ValueError('nice')
    if op=='batch' and type(value)!=bool:
        raise ValueError('batch')
    if op=='affinity' and (not isinstance(value,set) or not value or
            any(type(n)!=int or not 0<=n<65536 for n in value)):
        raise ValueError('affinity')
    return schedule(targets[0],op,value)


def arguments(op,targets,value):
    if op=='affinity':
        param=','.join(map(str,sorted(value)))
    elif op in ('nice','batch'):
        param=str(int(value))
    else:
        param='none'
    return [op,param,*(':'.join(map(str,t)) for t in targets)]


def main(args):
    if os.geteuid()!=0 or not 3<=len(args)<=LIMIT+2:
        return 2
    try:
        op,param,*raw=args
        targets=[tuple(map(int,t.split(':'))) for t in raw]
        if any(t and t[0]==os.getppid() for t in targets):
            return 3
        if op=='affinity':
            value=set(map(int,param.split(',')))
        elif op=='nice':
            value=int(param)
        elif op=='batch' and param in ('0','1'):
            value=param=='1'
        elif param=='none':
            value=None
        else:
            return 2
        execute(op,targets,value)
    except Protected:
        return 3
    except (ProcessLookupError,FileNotFoundError):
        return 4
    except Partial as exc:
        print(exc.args[0])
        return 5
    except (ValueError,IndexError,OverflowError):
        return 2
    except (OSError,AttributeError) as exc:
        print(getattr(exc,'errno',0) or 0)
        return 6
    return 0


if __name__=='__main__':
    sys.exit(main(sys.argv[1:]))
