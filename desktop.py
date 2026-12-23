# SPDX-License-Identifier: GPL-3.0-or-later
"""XDG startup entries and read-only discovery of systemd sessions and units."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from gi.repository import GLib
from languages import tr, current


def command(args,timeout=5):
    proc = subprocess.run(args,env={**os.environ,'LC_ALL':'C'},timeout=timeout,stdin=subprocess.DEVNULL,
                          capture_output=True,text=True,errors='replace')
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or args[0])
    return proc.stdout


def sessions():
    data = json.loads(command(['loginctl','list-sessions','--json=short','--no-pager']))
    result = {}
    for s in data:
        if s.get('class','user') not in ('user','user-early','user-light','user-incomplete'):
            continue
        result.setdefault(int(s['uid']),[]).append(str(s['session']))
    return result


def services():
    result, errors = [], []
    for scope in ('system','user'):
        try:
            data = json.loads(command(['systemctl','--'+scope,'list-units','--type=service',
                                       '--all','--no-pager','--output=json']))
            for unit in data:
                result.append((unit['unit'],scope,unit['active'],unit['sub'],unit['description'] or ''))
        except (OSError,RuntimeError,ValueError,subprocess.TimeoutExpired) as exc:
            errors.append(str(exc))
    return result,errors


ESSENTIAL=frozenset(('dbus','dbus-broker','polkit','systemd-logind','systemd-udevd',
    'systemd-journald','systemd-networkd','systemd-resolved','display-manager','lightdm',
    'gdm','gdm3','sddm','NetworkManager','xrdp','xrdp-sesman','ssh','sshd','systemd',
    'systemd-user-sessions','networking','user','init','systemd-shutdown'))


def protected_service(name,scope):
    unit=name.removesuffix('.service').split('@',1)[0]
    return unit in ('dbus','dbus-broker') or (scope=='system' and unit in ESSENTIAL)


def change_service(name,verb,scope='user'):
    if scope not in ('system','user') or verb not in ('start','stop','restart') or not name.endswith('.service') or any(x in name for x in '*?[]/'):
        raise ValueError(name)
    if protected_service(name,scope):
        raise ValueError(tr('Protected service.'))
    if scope=='user':
        command(['/usr/bin/systemctl','--user','--no-ask-password',verb,'--',name])
    else:
        # systemd checks manage-units via Polkit. No privileged Task Meter or sudo.
        command(['/usr/bin/systemctl','--system','--no-pager',verb,'--',name],timeout=180)


def keyfile(path):
    data = GLib.KeyFile()
    flags = GLib.KeyFileFlags.KEEP_COMMENTS | GLib.KeyFileFlags.KEEP_TRANSLATIONS
    data.load_from_file(str(path),flags)
    return data


def visible_in_session(only, excluded):
    # XDG_CURRENT_DESKTOP is ordered. Entries use semicolons, sessions use colons.
    allowed = set(filter(None,only.split(';')))
    denied = set(filter(None,excluded.split(';')))
    for name in os.environ.get('XDG_CURRENT_DESKTOP','').split(':'):
        if name and name in allowed:
            return True
        if name and name in denied:
            return False
    return not allowed


def startup():
    user = Path(GLib.get_user_config_dir())/'autostart'
    roots = [user]+[Path(d)/'autostart' for d in GLib.get_system_config_dirs()]
    seen = set()
    result = []
    group = 'Desktop Entry'
    for root in roots:
        for path in sorted(root.glob('*.desktop')):
            if path.name in seen:
                continue
            seen.add(path.name)
            try:
                data = keyfile(path)
                def get(key,default=''):
                    try:
                        return data.get_string(group,key)
                    except GLib.Error:
                        return default
                if not visible_in_session(get('OnlyShowIn'),get('NotShowIn')):
                    continue
                hidden = get('Hidden','false').lower()=='true'
                if not get('Exec') and not hidden:
                    continue
                try:
                    name = data.get_locale_string(group,'Name',current)
                except GLib.Error:
                    name = path.stem
                missing = get('TryExec') and not shutil.which(get('TryExec'))
                result.append((name or path.stem,hidden,path,root==user,get('Icon'),bool(missing)))
            except (GLib.Error,OSError):
                continue
    return result


def set_hidden(source,hidden):
    directory = Path(GLib.get_user_config_dir())/'autostart'
    directory.mkdir(parents=True,exist_ok=True)
    dest = directory/source.name
    if dest.is_symlink() or (source!=dest and dest.exists()):
        raise RuntimeError(tr('Entry changed. Refresh and try again.'))
    data = keyfile(source)
    if not hidden and not data.has_group('Desktop Entry'):
        raise RuntimeError(tr('Invalid startup entry'))
    if not hidden:
        try:
            data.get_string('Desktop Entry','Exec')
        except GLib.Error:
            for root in GLib.get_system_config_dirs():
                original = Path(root)/'autostart'/source.name
                if original.is_file():
                    data = keyfile(original)
                    break
            data.get_string('Desktop Entry','Exec')
    data.set_boolean('Desktop Entry','Hidden',hidden)
    content = data.to_data()[0]
    with tempfile.NamedTemporaryFile(dir=directory,mode='w',encoding='utf8',delete=False) as f:
        f.write(content)
    try:
        os.replace(f.name,dest)
    finally:
        Path(f.name).unlink(missing_ok=True)

