# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux/GTK benchmark. Usage: python3 benchmark.py source-dir label mode [seconds]."""
import json
import os
from pathlib import Path
import resource
import statistics
import sys
import tempfile
import time

root,label,mode=sys.argv[1:4]
seconds=int(sys.argv[4]) if len(sys.argv)>4 else 15
assert mode in ('off','main','all','tasks') and seconds>=5
sys.path.insert(0,str(Path(root).resolve()))
import taskmtr
import preferences
from taskmtr import Window, Gtk, GLib


def cpu():
    def cost(who):
        u=resource.getrusage(who)
        return u.ru_utime+u.ru_stime
    return time.monotonic(),cost(resource.RUSAGE_SELF),cost(resource.RUSAGE_CHILDREN)


def memory():
    fields={}
    for line in Path('/proc/self/smaps_rollup').read_text().splitlines()[1:]:
        if ':' in line:
            k,v=line.split(':',1)
            fields[k]=int(v.split()[0])/1024
    return (fields['Rss'],fields['Pss'],fields['Private_Clean']+fields['Private_Dirty'])


def phase(hidden):
    assert w.tray and w.tray.is_embedded()
    assert bool(w.hidden_by_tray)==hidden and w.get_visible()!=hidden
    if mode!='tasks':
        assert w.cards and w.page()=='performance' and w.plot.get_visible()==(mode!='off')
    assert w.charts.get_active()==(mode!='off')
    assert all(r.mini.get_visible()==(mode=='all') for r in w.cards.values())
    start=cpu()
    measurements=[]
    count=w.counter
    for i in range(seconds):
        yield max(1,round(1000*(start[0]+i+1-time.monotonic())))
        measurements.append(memory())
    end=cpu()
    assert bool(w.hidden_by_tray)==hidden and w.get_visible()!=hidden
    dt=end[0]-start[0]
    data=dict(build=label,mode=mode,hidden=hidden,seconds=round(dt,3),
              cpu=round(100*(end[1]-start[1])/dt,4),children=round(100*(end[2]-start[2])/dt,4),
              frames=w.counter-count,processes=getattr(w,'process_count',len(w.processes)),width=w.get_size()[0],height=w.get_size()[1])
    for k,values in zip(('rss','pss','uss'),zip(*measurements)):
        data[k]=round(statistics.median(values),3)
    print(json.dumps(data),flush=True)


def sequence():
    yield 4400
    yield from phase(False)
    w.iconify()
    yield 2100
    yield from phase(True)
    Gtk.main_quit()


def advance():
    delay=next(steps,None)
    if delay:
        GLib.timeout_add(delay,advance)


def fail(*args):
    sys.__excepthook__(*args)
    os._exit(1)


class Measured(Window):
    counter=0
    def update_data(self,data):
        self.counter+=1
        return super().update_data(data)


sys.excepthook=fail
with tempfile.TemporaryDirectory() as tmp:
    preferences.FILE=Path(tmp)/'prefs.json'
    taskmtr.CONFIG=Path(tmp)/'gpu'
    taskmtr.CONFIG.write_text('não')
    preferences.save(dict(preferences.DEFAULT,start='tasks' if mode=='tasks' else 'performance',
                          charts=mode!='off',minis=mode=='all',tray=True,hide_tray=True,speed='normal'))
    w=Measured()
    steps=sequence()
    GLib.idle_add(advance)
    GLib.timeout_add_seconds(2*seconds+25,lambda:os._exit(2))
    Gtk.main()
