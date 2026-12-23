# SPDX-License-Identifier: GPL-3.0-or-later
"""Isolate process collection in alternating pairs, without GTK."""
import json
import os
import time
import monitor

def run(count=80):
    native=monitor.native_collector()
    if not native:
        raise SystemExit('Rust collector unavailable')
    def rust(names,rate,total):
        return native.sample(names,rate,total,monitor.username)
    methods={'python':monitor.python_processes,'rust':rust}
    previous={k:{} for k in methods}
    for i in range(count+4):
        names=[n for n in os.listdir('/proc') if n.isdigit()]
        result={'pair':i-3,'pids':len(names)}
        for key in (list(methods) if i%2 else list(reversed(methods))):
            current={}
            def rate(k,v):
                current[k]=v
                return monitor.delta(v,previous[key].get(k),1)
            start=time.thread_time_ns()
            rows,batch=methods[key](names,rate,100)
            result[key]=(time.thread_time_ns()-start)/1e6
            previous[key]=current
            assert os.getpid() in rows
        if i>=4:
            print(json.dumps(result))

if __name__=='__main__':
    run()
