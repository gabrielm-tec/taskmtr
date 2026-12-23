# SPDX-License-Identifier: GPL-3.0-or-later
"""Run with python3 -B benchmark_processes.py SOURCE LABEL normal|high|low [updates].
The parent takes memory readings outside the GTK process. No application settings are saved.
"""
import os
import sys
import time
from pathlib import Path


def worker(root,label,speed,count):
    import resource
    sys.path.insert(0,str(Path(root).resolve()))
    import taskmtr
    import preferences
    from taskmtr import Gtk, GLib
    preferences.load=lambda:dict(preferences.DEFAULT,start='tasks',speed=speed,grouped=True,
                                 heat=True,tray=True,expanded=True,hidden={})
    preferences.save=lambda *_:None
    taskmtr.read=lambda *_:'não'
    taskmtr.Window.settings=lambda *_:False
    taskmtr.CONFIG=Path(__file__)

    def costs():
        r=resource.getrusage(resource.RUSAGE_CHILDREN)
        return time.monotonic(),time.process_time(),r.ru_utime+r.ru_stime,time.thread_time()

    class Test(taskmtr.Window):
        frames=0
        def update_data(self,data):
            assert not isinstance(data,str),data
            result=super().update_data(data)
            self.frames+=1
            if self.frames>=3:
                GLib.timeout_add(220,self.report,self.frames)
            return result

        def report(self,index):
            now=costs()
            if index==3:
                self.base=now
            assert self.page()=='tasks' and self.get_mapped() and self.tray.is_embedded()
            assert self.monitor.full_sample and self.processes and len(self.table.get_columns())==7
            assert all(c.get_visible() for c in self.table.get_columns())
            assert self.prefs['speed']==speed and self.prefs['heat'] and self.prefs['grouped']
            print('frame',index-3,len(self.processes),*self.get_size(),flush=True)
            if index==3+count:
                print('cost',*(x-y for x,y in zip(now,self.base)),flush=True)
                GLib.timeout_add(120,Gtk.main_quit)
            return False

    def fail(*args):
        sys.__excepthook__(*args)
        os._exit(1)
    sys.excepthook=fail
    app=Test()
    GLib.timeout_add_seconds(int((count+4)*preferences.SPEEDS[speed]/1000+30),lambda:os._exit(2))
    Gtk.main()


def run(root,label,speed,count):
    import subprocess
    import statistics
    import json
    cmd=[sys.executable,'-B',__file__,root,label,speed,str(count),'--worker']
    samples=[]
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True) as proc:
        for line in proc.stdout:
            fields=line.split()
            if fields[0]=='cost':
                elapsed,cpu,children,gui=map(float,fields[1:])
            elif fields[0]=='frame':
                n,pids,width,height=map(int,fields[1:])
                assert n==len(samples)
                data=Path(f'/proc/{proc.pid}/smaps_rollup').read_text()
                memory={r.split(':')[0]:int(r.split()[1])/1024 for r in data.splitlines()[1:] if ':' in r}
                samples.append((pids,memory['Rss'],memory['Pss'],memory['Private_Dirty']+memory['Private_Clean']))
        assert proc.wait()==0 and len(samples)==count+1
    pids,rss,pss,uss=[statistics.median(s) for s in zip(*samples)]
    print(json.dumps(dict(build=label,speed=speed,updates=count,seconds=round(elapsed,4),
         period_ms=round(1000*elapsed/count,2),pids=pids,width=width,height=height,
         cpu=round(100*cpu/elapsed,4),children=round(100*children/elapsed,4),
         gui=round(100*gui/elapsed,4),total=round(100*(cpu+children)/elapsed,4),
         rss=round(rss,3),pss=round(pss,3),uss=round(uss,3))),flush=True)


if __name__=='__main__':
    root,label,speed=sys.argv[1:4]
    count=int(sys.argv[4]) if len(sys.argv)>4 else {'normal':18,'high':30,'low':5}[speed]
    (worker if '--worker' in sys.argv else run)(root,label,speed,count)

