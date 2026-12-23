# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux collector bridge. All deltas use the same history as the Python path."""
from _taskmtr import scan_v1
import os
import struct
from collections import defaultdict
from tcp_linux import counters

ROW=struct.Struct('=IIIiIQQQQBBHH')
def snapshot(names):
    sockets=counters()
    ids=[int(p) for p in names]
    ids.extend(sockets)
    data=struct.pack(f'={len(ids)}I',*ids)
    out=scan_v1(data,len(names))
    size=len(out)
    count,=struct.unpack_from('=I',out)
    if not count and names:
        raise ValueError('no processes')
    pos=4
    records=[]
    for _ in range(count):
        pid,uid,ppid,nice,threads,start,ticks,rss,io,state,batch,n,m=ROW.unpack_from(out,pos)
        pos+=ROW.size
        name=out[pos:pos+n].decode(errors='replace')
        pos+=n
        exe=out[pos:pos+m].decode(errors='replace')
        pos+=m
        records.append((pid,uid,ppid,nice,threads,start,ticks,rss,io,chr(state),batch,name,exe))
    if pos>size:
        raise ValueError('truncated process data')
    tcp={(pid,str(i)):sockets[i] for i,pid in struct.iter_unpack('=II',out[pos:size])}
    return records,tcp


def sample(names,rate,total,username):
    records,tcp=snapshot(names)
    page=os.sysconf('SC_PAGE_SIZE')
    net=defaultdict(float)
    for (pid,inode),value in tcp.items():
        v=rate(('tcp',pid,inode),value)
        if v is not None:
            net[pid]+=v
    rows={}
    batch=set()
    for pid,uid,ppid,nice,threads,start,ticks,rss,io,state,is_batch,name,exe in records:
        if is_batch:
            batch.add(pid)
        usage=rate((str(pid),start),ticks)
        percent=100*usage/total if total and usage is not None else -1.
        disk=rate(('io',pid,start),io) if io!=2**64-1 else None
        rows[pid]=(name,username(uid),percent,rss*page,state,start,uid,
                   disk if disk is not None else -1,net.get(pid,-1),ppid,nice,threads,exe)
    return rows,batch
