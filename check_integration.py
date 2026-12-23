# SPDX-License-Identifier: GPL-3.0-or-later
"""Run using sh check_integration.sh with disposable XFCE settings."""
import os
from pathlib import Path
import gi
gi.require_version('Gtk','3.0')
gi.require_version('Gdk','3.0')
import integration as i

if __name__=='__main__':
    if os.environ.get('TASKMTR_ISOLATED')!='yes' or not __debug__:
        raise SystemExit("Use sh check_integration.sh")
    assert Path(os.environ['HOME'])==i.STATE.parents[2]==i.LAUNCHER.parents[3]
    key=i.PREFIX+i.DEFAULT
    other='<Primary><Alt>F10'
    yes=lambda _:True
    before=i.bindings().get(key)
    i.change(key,'xfce4-taskmanager')
    i.assign(i.DEFAULT,lambda _:False)
    assert i.bindings()[key]=='xfce4-taskmanager' and not i.saved()
    i.assign(i.DEFAULT,yes)
    assert i.bindings()[key]=='taskmtr'
    i.assign(other,yes)
    assert i.bindings()[key]=='xfce4-taskmanager' and i.bindings()[i.PREFIX+other]=='taskmtr'
    i.assign(None,yes)
    assert i.PREFIX+other not in i.bindings()
    i.assign(i.DEFAULT,yes)
    i.change(key,'external')
    i.assign(None,yes)
    assert i.bindings()[key]=='external'
    i.change(key,before)
    i.toggle_launcher(True)
    app=i.Gio.DesktopAppInfo.new(i.ENTRY)
    assert app.get_executable()=='taskmtr'
    i.toggle_launcher(False)
    assert not i.LAUNCHER.exists()
    i.LAUNCHER.write_text('custom')
    try:
        i.toggle_launcher(True)
    except FileExistsError:
        pass
    else:
        raise AssertionError()
    assert i.LAUNCHER.read_text()=='custom'
    print('PASS shortcut conflict, replacement, custom, restore, external edit, launcher')

