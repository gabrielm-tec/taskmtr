# SPDX-License-Identifier: GPL-3.0-or-later
"""Opt-in per-user launcher and XFCE shortcut integration."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from gi.repository import Gdk, Gtk, GLib, Gio
from languages import tr, SETTING

CHANNEL='xfce4-keyboard-shortcuts'
PREFIX='/commands/custom/'
DEFAULT='<Primary><Shift>Escape'
STATE=SETTING.with_name('shortcut.json')
ENTRY='xfce4-taskmanager.desktop'
LAUNCHER=Path(GLib.get_user_data_dir())/'applications'/ENTRY
DESKTOP="""[Desktop Entry]
Type=Application
Name=Task Meter
GenericName=Task Manager
GenericName[pt_BR]=Gerenciador de tarefas
Exec=taskmtr
Icon=taskmtr
Terminal=false
NoDisplay=true
X-TaskMeter-Override=true
"""


OWN_LAUNCHERS=(DESKTOP, DESKTOP.replace('Icon=taskmtr','Icon=utilities-system-monitor'))


def toggle_launcher(enable):
    if enable:
        LAUNCHER.parent.mkdir(parents=True,exist_ok=True)
        with LAUNCHER.open('x',encoding='utf8') as f:
            f.write(DESKTOP)
    elif not LAUNCHER.is_symlink() and LAUNCHER.read_text('utf8') in OWN_LAUNCHERS:
        LAUNCHER.unlink()
    else:
        raise ValueError(tr('This launcher was customized. No changes made.'))


def request(method,signature,*args):
    bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
    return bus.call_sync('org.xfce.Xfconf','/org/xfce/Xfconf','org.xfce.Xfconf',method,
        GLib.Variant('(s'+signature+')',(CHANNEL,*args)),None,Gio.DBusCallFlags.NONE,2000,None).unpack()


def bindings():
    return request('GetAllProperties','s','/')[0]


def change(path,value):
    if value is None:
        request('ResetProperty','sb',path,False)
    else:
        request('SetProperty','sv',path,GLib.Variant('s',value))


def saved():
    if not STATE.exists():
        return None
    value=json.loads(STATE.read_text('utf8'))
    if (not isinstance(value,dict) or not isinstance(value.get('path'),str)
            or not value['path'].startswith(PREFIX) or '/' in value['path'][len(PREFIX):]
            or not Gtk.accelerator_parse(value['path'][len(PREFIX):])[0]
            or 'before' not in value or not isinstance(value['before'],(str,type(None)))):
        raise ValueError(tr('Invalid shortcut backup.'))
    return value


def save(value):
    if value is None:
        STATE.unlink(missing_ok=True)
        return
    STATE.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=STATE.parent,delete=False) as f:
        json.dump(value,f)
    os.replace(f.name,STATE)


def assign(accel,confirm):
    # Never reset an unrelated property or a shortcut edited outside Task Meter.
    values=bindings()
    old=saved()
    if old and values.get(old['path'])!='taskmtr':
        if confirm(tr('This shortcut changed outside Task Meter. Forget the backup and keep the current assignment?')):
            save(None)
        return
    if not accel:
        if old:
            change(old['path'],old['before'])
            save(None)
        return
    key,mods=Gtk.accelerator_parse(accel)
    if not key or not mods or not Gtk.accelerator_valid(key,mods):
        raise ValueError(tr('Use a modifier and a key.'))
    path=PREFIX+accel
    for name in values:
        if not name.startswith((PREFIX,'/xfwm4/custom/')) or name.count('/')!=3:
            continue
        binding=name.split('/')[-1]
        if tuple(Gtk.accelerator_parse(binding))!=(key,mods):
            continue
        if not name.startswith(PREFIX):
            raise ValueError(tr('This shortcut belongs to the window manager. Choose another.'))
        path=name
    if old and old['path']==path:
        return
    previous=values.get(path)
    if previous is not None and not confirm(tr('Replace this shortcut? The previous command will be saved.')+'\n'+str(previous)):
        return
    if bindings()!=values:
        raise ValueError(tr('Shortcuts changed. Try again.'))
    save(dict(path=path,before=previous))
    try:
        change(path,'taskmtr')
        if old:
            change(old['path'],old['before'])
    except GLib.Error:
        try:
            if bindings().get(path)=='taskmtr':
                change(path,previous)
        finally:
            save(old)
        raise


def capture(window):
    d=Gtk.Dialog(title=tr('Press a shortcut'),transient_for=window,modal=True)
    d.add_button(tr('Cancel'),Gtk.ResponseType.CANCEL)
    hint=Gtk.Label(label=tr('Use a modifier and a key.'),margin=24)
    d.get_content_area().add(hint)
    result=[]
    def press(dialog,event):
        mods=event.state & Gtk.accelerator_get_default_mod_mask()
        if event.keyval==Gdk.KEY_Escape and not mods:
            dialog.response(Gtk.ResponseType.CANCEL)
        elif not event.is_modifier and mods and Gtk.accelerator_valid(event.keyval,mods):
            result.append(Gtk.accelerator_name(Gdk.keyval_to_lower(event.keyval),mods))
            dialog.response(Gtk.ResponseType.OK)
        return True
    d.connect('key-press-event',press)
    d.show_all()
    answer=d.run()
    d.destroy()
    return result[0] if answer==Gtk.ResponseType.OK and result else None


def add_settings(window,section,line):
    section(tr('Desktop integration'))
    desktop=os.getenv('XDG_CURRENT_DESKTOP','').split(':')
    def button(frame,title,fn):
        b=Gtk.Button(label=title,valign=Gtk.Align.CENTER)
        def run(*_):
            try:
                fn()
            except (OSError,ValueError,GLib.Error) as e:
                window.dialog(tr('Operation failed'),str(e))
        b.connect('clicked',run)
        frame.pack_start(b,False,False,0)
        return b
    if os.geteuid()==0:
        line('dialog-warning',tr('Open as a regular user to change desktop shortcuts.'))
        return
    if 'XFCE' not in desktop or not shutil.which('taskmtr'):
        frame=line('preferences-desktop-keyboard',tr('Global shortcut'),
            tr('Assign Ctrl+Shift+Esc or another shortcut to taskmtr in your desktop settings. Install Task Meter first.'))
        options={'KDE':['systemsettings','kcm_keys'],'GNOME':['gnome-control-center','keyboard'],
                 'XFCE':['xfce4-keyboard-settings'],'MATE':['mate-keybinding-properties'],
                 'X-Cinnamon':['cinnamon-settings','keyboard'],'LXQt':['lxqt-config-globalkeyshortcuts']}
        command=next((options[k] for k in desktop if k in options and shutil.which(options[k][0])),None)
        if command:
            button(frame,tr('Open settings'),lambda:subprocess.Popen(command))
        return
    def confirm(message):
        return window.dialog(tr('Desktop integration'),message,tr('Apply'))
    if any((Path(folder)/'applications'/ENTRY).is_file() for folder in GLib.get_system_data_dirs()):
        frame=line('taskmtr',tr('Default task manager'),
            tr('Redirect the XFCE task manager launcher for this account. Direct commands and shortcuts are separate.'))
        def ours():
            try:
                return not LAUNCHER.is_symlink() and LAUNCHER.read_text('utf8') in OWN_LAUNCHERS
            except (OSError,UnicodeError):
                return False
        def toggle():
            enable=not ours()
            if enable and (LAUNCHER.exists() or LAUNCHER.is_symlink()):
                raise ValueError(tr('This launcher was customized. No changes made.'))
            toggle_launcher(enable)
            default.set_label(tr('Restore') if enable else tr('Set as default'))
        default=button(frame,tr('Restore') if ours() else tr('Set as default'),toggle)
    frame=line('preferences-desktop-keyboard',tr('Global shortcut'),
        tr('Choose a shortcut or restore its previous command.'))
    current=Gtk.Label()
    frame.pack_start(current,False,False,0)
    def update():
        record=saved()
        current.set_text(Gtk.accelerator_get_label(*Gtk.accelerator_parse(record['path'][len(PREFIX):])) if record else '')
        restore.set_sensitive(bool(record))
    def apply(accel):
        assign(accel,confirm)
        update()
    def custom():
        accel=capture(window)
        if accel:
            apply(accel)
    button(frame,'Ctrl+Shift+Esc',lambda:apply(DEFAULT))
    button(frame,tr('Custom…'),custom)
    restore=button(frame,tr('Restore'),lambda:apply(None))
    try:
        update()
    except (OSError,ValueError):
        current.set_text('⚠')

