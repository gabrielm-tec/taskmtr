# SPDX-License-Identifier: GPL-3.0-or-later
"""Teste de interação para uma sessão gráfica GTK 3. Não envia sinais."""
import os
import sys
import tempfile
import preferences
from pathlib import Path
from taskmtr import Window, Gtk, GLib
from pages import PID, RAM, NAME, USER, PATH


def fail(*args):
    sys.__excepthook__(*args)
    os._exit(1)


def steps(w):
    while len(w.history.get('CPU',()))<2:
        yield 250
    w.navigate("performance")
    while not w.cards:
        yield 100
    for key,row in list(w.cards.items()):
        w.listing.select_row(row)
        assert w.key==key
        model,bus,subtitle=w.devices.get(key,('','',''))
        if key.startswith('Disco'):
            assert '/'+key.partition(' · ')[2] not in row.title.get_text()
            for medium in ('SSD','HDD'):
                if medium in bus:
                    assert medium in subtitle and medium==w.details[key][1][2][1]
        if bus:
            assert '('+bus+')' in row.title.get_text()
        assert w.subtitle.get_visible()==bool(subtitle)
        assert w.subtitle.get_text()==subtitle
        if model:
            assert w.device.get_text()==model
        yield 200
    w.navigate('options')
    w.charts.set_active(False)
    assert not w.plot.get_visible()
    w.charts.set_active(True)
    w.navigate('tasks')
    w.query.set_text(str(os.getpid()))
    yield 450
    model=w.table.get_model()
    assert any(r[PID]==os.getpid() for r in model)
    assert all(str(os.getpid()) in ' '.join(str(r[i]) for i in (NAME,PID,USER,PATH)) for r in model)
    w.query.set_text('')
    model.set_sort_column_id(RAM,Gtk.SortType.DESCENDING)
    yield 500
    rss=[r[RAM] for r in model]
    assert rss==sorted(rss,reverse=True)
    for page in ('startup','users','services','details'):
        w.navigate(page)
        yield 300
        while page in w.loading:
            yield 150
        print(page,len(w.tables[page].get_model()),w.errors.get(page,''))
        if page in ('users','details'):
            assert len(w.tables[page].get_model())>0
        if page=='users':
            table=w.tables[page]
            table.get_selection().select_path(0)
            w.go_details()
            assert w.page()=='details' and w.focus_filter[0]=='uid'
            yield 250
    w.navigate('tasks')
    table=w.tables['tasks']
    for row in table.get_model():
        if row[PID]<0:
            table.expand_row(row.path,False)
            table.get_selection().select_path(row.path)
            assert not w.finish.get_sensitive()
            w.go_details()
            assert w.focus_filter[0]=='group'
            yield 200
            break
    w.pause.set_active(True)
    old=len(w.history['CPU'])
    yield 1400
    assert len(w.history['CPU'])==old
    w.pause.set_active(False)
    w.navigate('performance')
    w.listing.select_row(w.cards['CPU'])
    w.cores.set_active(True)
    yield 2300
    assert len(w.history['CPU'])>old
    assert len(w.logical)>0
    print('Interface verificada com',len(w.logical),'processadores lógicos.')
    Gtk.main_quit()


if __name__=='__main__':
    sys.excepthook=fail
    Window.settings=lambda *_:False
    config=tempfile.TemporaryDirectory()
    preferences.FILE=Path(config.name)/'preferences.json'
    window=Window()
    tests=steps(window)
    def advance():
        ms=next(tests,None)
        if ms:
            GLib.timeout_add(ms,advance)
    GLib.idle_add(advance)
    GLib.timeout_add_seconds(45,lambda:os._exit(2))
    Gtk.main()
