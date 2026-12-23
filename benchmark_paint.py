# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare GTK draws with a fixed process table. No settings are written.
Usage: python3 -B benchmark_paint.py SOURCE system|light|dark [image.png]
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
import taskmtr
import preferences
import cairo
from taskmtr import Gtk,GLib

theme=sys.argv[2]
assert theme in ('system','light','dark')
preferences.load=lambda:dict(preferences.DEFAULT,theme=theme,expanded=True,start='tasks')
preferences.save=lambda *_:None
taskmtr.Window.settings=lambda *_:False

def fail(*args):
    sys.__excepthook__(*args)
    os._exit(1)

sys.excepthook=fail
w=taskmtr.Window()
v=w.table

def stage():
    w.pause.set_active(True)
    w.metrics={'CPU':(24,None,''),'Memória':(39,None,'')}
    w.ram=2**33
    w.processes={i:('a'+str(i),'me',i/10,i*1048576,'S' if i%3 else 'R',1,1000,
                    i*20,-1,0,0,2,'/bin/'+str(i)) for i in range(1,40)}
    w.render()
    v.set_cursor(Gtk.TreePath.new_from_string('4'))
    GLib.timeout_add(400,measure)

def measure():
    width,height=v.get_allocated_width(),v.get_allocated_height()
    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,width,height)
    cr=cairo.Context(surface)
    for _ in range(5):
        v.draw(cr)
    start=time.thread_time_ns()
    for _ in range(60):
        v.draw(cr)
    elapsed=(time.thread_time_ns()-start)/60e6
    surface.flush()
    if len(sys.argv)>3:
        surface.write_to_png(sys.argv[3])
    print(json.dumps(dict(theme=theme,renderer=v.get_column(3).get_cells()[0].__gtype__.name,
        width=width,height=height,ms=elapsed,sha256=hashlib.sha256(surface.get_data()).hexdigest())))
    Gtk.main_quit()

GLib.timeout_add(700,stage)
GLib.timeout_add_seconds(15,lambda:os._exit(2))
Gtk.main()
