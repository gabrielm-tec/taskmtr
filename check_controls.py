# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise actual GTK right-click handlers without changing desktop preferences."""
import tempfile
import sys
import os
from pathlib import Path
from taskmtr import Window, Gtk, GLib, Gdk, tr
import preferences
from pages import PID, RAM


def secondary_click(widget,window,x,y):
    event=Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
    event.window=window
    event.button=3
    event.time=Gtk.get_current_event_time()
    event.set_device(window.get_display().get_default_seat().get_pointer())
    event.x=x
    event.y=y
    origin=window.get_origin()
    event.x_root=origin[-2]+x
    event.y_root=origin[-1]+y
    widget.event(event)


def run(w):
    while not w.metrics:
        yield 200
    from taskmtr import VERSION
    assert w.about_button.get_allocation().y>w.nav['options'].get_allocation().y
    for expanded in (False,True):
        w.menu.set_active(expanded)
        yield 150
        w.about_button.clicked()
        yield 250
        while w.about_loading:
            yield 100
        assert w.page()=='about' and w.summary_body.get_children()
        assert w.about_version.get_text()==VERSION
        assert not w.query.get_visible() and not w.pause.get_visible()
        assert not any(isinstance(x,Gtk.AboutDialog) for x in Gtk.Window.list_toplevels())
        w.credits.set_expanded(True)
        yield 300
        assert w.credits.get_child().get_mapped()
        w.credits.set_expanded(False)
        yield 300
        assert w.page()=='about'
    print('About OK')
    w.navigate('options')
    settings=Gtk.Settings.get_default()
    original=settings.get_property('gtk-theme-name')
    for mode in ('dark','light','system'):
        w.theme_buttons[mode].set_active(True)
        yield 200
        print('Theme',mode,settings.get_property('gtk-theme-name'))
        assert preferences.load()['theme']==mode
    assert original==settings.get_property('gtk-theme-name')
    w.controls['start'].set_active_id('performance')
    w.controls['speed'].set_active_id('high')
    w.controls['top'].set_active(True)
    w.controls['minimized'].set_active(True)
    assert preferences.load()['minimized']
    assert preferences.load()['start']=='performance'
    assert preferences.load()['top']
    old=len(w.history['CPU'])
    yield 1600
    assert len(w.history['CPU'])>=old+2
    w.controls['top'].set_active(False)
    w.controls['minimized'].set_active(False)
    w.controls['speed'].set_active_id('normal')
    for page in ('tasks','details','users','services','startup'):
        w.navigate(page)
        yield 300
        while page in w.loading:
            yield 100
        view=w.tables[page]
        if not len(view.get_model()):
            print('No rows',page)
            continue
        row=Gtk.TreePath.new_from_string('0')
        area=view.get_cell_area(row,view.get_column(0))
        w.active_popup=None
        secondary_click(view,view.get_bin_window(),area.x+8,area.y+area.height//2)
        yield 150
        menu=w.active_popup
        assert menu is not None and menu.get_visible(),page
        print(page,[entry.get_label() for entry in menu.get_children()])
        assert w.selection()
        if page=='tasks':
            menu.popdown()
            menu.get_children()[-1].activate()
            yield 150
            assert not w.prefs['grouped']
            assert all(r[PID]>0 for r in view.get_model())
            w.controls['grouped'].set_active(True)
        else:
            menu.popdown()
        yield 100
    w.navigate('tasks')
    yield 300
    w.active_popup=None
    model=w.table.get_model()
    model.set_sort_column_id(RAM,Gtk.SortType.DESCENDING)
    for enabled in (False,True):
        w.controls['heat'].set_active(enabled)
        yield 350
        amounts=[r[RAM] for r in model]
        assert amounts and amounts==sorted(amounts,reverse=True)
        for it in w.table.index.values():
            row=model[it]
            assert row[14]==(str(row[PID]) if row[PID]>=0 else '')
            for idx in range(4,8):
                assert row[15+idx-4]==w.metric_text(idx,row[idx])
                assert (row[19+idx-4].alpha>0)==enabled
    print('Sorted process values, PID and heat OK')
    header=w.table.get_column(0).get_button()
    secondary_click(header,header.get_window(),10,10)
    yield 150
    assert w.active_popup and w.active_popup.get_visible()
    menu=w.active_popup
    menu.popdown()
    assert not menu.get_children()[0].get_sensitive()
    menu.get_children()[1].activate()
    assert not w.table.get_column(1).get_visible()
    assert w.tables['details'].get_column(1).get_visible()
    assert preferences.load()['hidden']['tasks']==[PID]
    print('Columns OK')
    w.navigate('performance')
    yield 300
    # A Wayland frame may arrive after navigation, especially on a VM.
    for _ in range(50):
        w.check_resize()
        if w.listing.get_row_at_y(35) is not None:
            break
        yield 100
    assert w.listing.get_row_at_y(35) is not None, 'No performance row at click location'
    for widget in (w.graph,w.listing):
        w.active_popup=None
        x,y=widget.translate_coordinates(w,30,35)
        if widget.get_has_window():
            x,y=30,35
        secondary_click(widget,widget.get_window(),x,y)
        yield 150
        assert w.active_popup and w.active_popup.get_visible()
        w.active_popup.popdown()
        yield 100
    menu=w.graph_menu()
    menu.get_children()[0].activate()
    assert w.prefs['logical']
    w.dialog=lambda *_:True
    w.reset_display()
    assert preferences.load()==preferences.DEFAULT
    print('Controls OK')
    Gtk.main_quit()


if __name__=='__main__':
    def fail(*args):
        sys.__excepthook__(*args)
        os._exit(1)
    sys.excepthook=fail
    with tempfile.TemporaryDirectory() as tmp:
        preferences.FILE=Path(tmp)/'prefs.json'
        Window.settings=lambda *_:False
        w=Window()
        steps=run(w)
        def advance():
            ms=next(steps,None)
            if ms:
                GLib.timeout_add(ms,advance)
        GLib.idle_add(advance)
        GLib.timeout_add_seconds(40,lambda:os._exit(2))
        Gtk.main()
