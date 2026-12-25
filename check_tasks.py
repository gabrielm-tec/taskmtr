# SPDX-License-Identifier: GPL-3.0-or-later
"""Run only against our own disposable worker and temporary preferences."""
import sys
import os
import tempfile
import shlex
from pathlib import Path
from unittest.mock import patch
import preferences
from taskmtr import Window, Gtk, GLib
from pages import PID
import taskops


def widgets(container,cls):
    for child in container.get_children():
        if isinstance(child,cls):
            yield child
        if isinstance(child,Gtk.Container):
            yield from widgets(child,cls)


def answer(callback):
    def apply():
        d=next(w for w in Gtk.Window.list_toplevels() if isinstance(w,Gtk.Dialog) and w.get_visible())
        callback(d)
        d.response(Gtk.ResponseType.OK)
        return False
    GLib.timeout_add(120,apply)


def test(w):
    w.navigate("performance")
    yield 1700
    assert w.charts.get_active() and w.plot.get_visible() and w.cards
    assert all(not r.mini.get_visible() for r in w.cards.values())
    w.minis.set_active(True)
    assert all(r.mini.get_visible() for r in w.cards.values())
    w.charts.set_active(False)
    assert not w.minis.get_sensitive() and not w.plot.get_visible()
    assert all(not r.mini.get_visible() for r in w.cards.values())
    w.charts.set_active(True)
    assert not w.minis.get_active()
    print('Graph modes OK')
    if w.tray and w.tray.is_embedded():
        if isinstance(w.tray,Gtk.StatusIcon):
            assert w.tray.get_pixbuf().get_width()>=16
            print('Tray OK',w.tray.get_size(),w.tray.get_tooltip_text())
        else:
            assert w.tray.data['IconPixmap']
            print('SNI OK',w.tray.data['ToolTip'][3])
        w.tray_menu(w.tray,3,0)
        yield 250
        assert w.active_popup.get_visible()
        w.active_popup.popdown()
        w.controls['hide_tray'].set_active(True)
        def activate():
            if isinstance(w.tray,Gtk.StatusIcon):
                w.tray_toggle()
            else:
                from indicator import PATH, ITEM
                import subprocess
                return subprocess.Popen(['busctl','--user','call',w.tray.bus.get_unique_name(),
                                         PATH,ITEM,'Activate','ii','0','0'])
        if isinstance(w.tray,Gtk.StatusIcon):
            w.iconify()
            request=None
        else:
            request=activate()
        yield 600
        assert w.hidden_by_tray and not w.get_visible()
        assert request is None or request.wait(timeout=1)==0
        request=activate()
        yield 500
        assert request is None or request.wait(timeout=1)==0
        assert w.get_visible() and not w.hidden_by_tray
        if not isinstance(w.tray,Gtk.StatusIcon):
            assert w.tray_minimize.get_visible()
            w.tray_minimize.clicked()
            yield 300
            assert w.hidden_by_tray and not w.get_visible()
            request=activate()
            yield 500
            assert request.wait(timeout=1)==0 and w.get_visible()
            w.controls['hide_tray'].set_active(False)
            assert not w.tray_minimize.get_visible()
            assert 'minimize' in w.get_titlebar().get_decoration_layout()
            print('Header button OK')
        print('Restore OK')
    else:
        assert not w.controls['hide_tray'].get_sensitive() and w.get_visible()
        print('No embedded tray')
    code='import time,threading;threading.Thread(target=time.sleep,args=(30,),daemon=True).start();time.sleep(30)'
    command=shlex.join([sys.executable,'-c',code])
    create=taskops.launch
    def start(cmd):
        child=create(cmd)
        workers.append(child)
        return child
    with patch.object(taskops,'launch',side_effect=start):
        answer(lambda d:next(widgets(d,Gtk.Entry)).set_text(command))
        w.run_button.clicked()
    p=workers[-1]
    yield 1400
    w.navigate('details')
    w.query.set_text(str(p.pid))
    yield 450
    view=w.tables['details']
    record=next(r for r in view.get_model() if r[PID]==p.pid)
    view.get_selection().select_path(record.path)
    target=w.selection()
    assert target[1]==p.pid
    tids=[int(t.name) for t in Path(f'/proc/{p.pid}/task').iterdir()]
    assert len(tids)==2
    cpus=os.sched_getaffinity(p.pid)
    first=min(cpus)
    def one_cpu(d):
        for control in widgets(d,Gtk.CheckButton):
            control.set_active(control.get_label()==f'CPU {first}')
    def set_nice(d):
        next(widgets(d,Gtk.SpinButton)).set_value(12)
    for op,configure,expected in [
        ('batch',lambda d:None,os.SCHED_BATCH),
        ('batch',lambda d:None,os.SCHED_OTHER),
        ('affinity',one_cpu,{first}),
        ('affinity',lambda d:[b.set_active(int(b.get_label().split()[1]) in cpus) for b in widgets(d,Gtk.CheckButton)],cpus),
        ('nice',set_nice,12)]:
        assert w.selection()==target and p.poll() is None
        answer(configure)
        w.configure_task(op)
        yield 650
        fn={'batch':os.sched_getscheduler,'affinity':os.sched_getaffinity,
            'nice':lambda tid:os.getpriority(os.PRIO_PROCESS,tid)}[op]
        assert all(fn(t)==expected for t in tids),(op,expected,[fn(t) for t in tids])
        print(op,expected,'both threads OK')
    import process_ops
    from languages import tr
    # Authorization branch under test never runs pkexec.
    w.pause.set_active(True)
    assert w.selection()==target
    with patch.object(process_ops,'execute',side_effect=PermissionError),patch.object(taskops,'elevate') as elevated:
        with patch.object(w,'dialog',return_value=False) as prompt:
            w.perform(target,'nice',[taskops.identity(target)],0,tr('Set priority'))
            yield 400
            prompt.assert_called_once()
            elevated.assert_not_called()
        with patch.object(w,'dialog',return_value=True):
            w.perform(target,'nice',[taskops.identity(target)],0,tr('Set priority'))
            yield 400
            elevated.assert_called_once_with('nice',[taskops.identity(target)],0)
    print('Retry after permission denial and cancellation OK')
    with patch.object(w,'dialog',return_value=False):
        w.end(operation='tree')
        w.end(operation='kill')
        assert p.poll() is None
    with patch.object(w,'dialog',return_value=True):
        w.end(operation='kill')
        yield 500
    assert p.wait(timeout=3)==-9
    print('Force end confirmation OK')
    try:
        taskops.apply(target,'nice',15)
    except (ProcessLookupError,FileNotFoundError):
        print('Stale PID rejected')
    else:
        raise AssertionError('stale PID')
    print('Tasks OK')
    Gtk.main_quit()


if __name__=='__main__':
    workers=[]
    def cleanup():
        for p in workers:
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=3)
    def fail(*args):
        sys.__excepthook__(*args)
        cleanup()
        os._exit(1)
    sys.excepthook=fail
    with tempfile.TemporaryDirectory() as tmp:
        preferences.FILE=Path(tmp)/'options.json'
        Window.settings=lambda *_:False
        w=Window()
        steps=test(w)
        def advance():
            delay=next(steps,None)
            if delay:
                GLib.timeout_add(delay,advance)
        GLib.idle_add(advance)
        GLib.timeout_add_seconds(28,lambda:(cleanup(),os._exit(2)))
        Gtk.main()
        cleanup()
