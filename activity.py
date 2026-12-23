# SPDX-License-Identifier: GPL-3.0-or-later
"""Unprivileged I/O sampling. Do not attribute a shared socket to one PID."""
import re
from tcp_linux import snapshot
from collections import defaultdict


def tcp_snapshot(text):
    sockets = {}
    for line in text.splitlines():
        owners = set(map(int,re.findall(r'\bpid=(\d+)',line)))
        ino = re.search(r'\bino:(\d+)',line)
        counts = re.findall(r'\bbytes_(?:sent|received):(\d+)',line)
        if len(owners)==1 and ino and counts:
            sockets[(owners.pop(),ino[1])] = sum(map(int,counts))
    return sockets


def tcp_rates(rate,pids=None):
    rates = defaultdict(float)
    values=snapshot(pids) if pids is not None else None
    if values is None:
        import subprocess
        try:
            result = subprocess.run(['/usr/bin/ss','-H','-O','-tinpe'],timeout=1,
                                    capture_output=True,text=True,errors='replace',check=True)
        except (OSError,subprocess.SubprocessError):
            return {}
        values=tcp_snapshot(result.stdout)
    for (pid,inode),total in values.items():
        speed = rate(('tcp',pid,inode),total)
        if speed is not None:
            rates[pid] += speed
    return dict(rates)


def process_io(data,rate,pid,start):
    if isinstance(data,str):
        data=data.encode()
    try:
        lines=data.splitlines()
        counters=[int(line.split(b':',1)[1]) for line in lines
                  if line.startswith((b'read_bytes:',b'write_bytes:'))]
        if len(counters)!=2:
            return None
        value=sum(counters)
    except ValueError:
        return None
    return rate(('io',pid,start),value)


def aggregate(records):
    def add(index):
        values = [r[index] for r in records]
        return sum(values) if all(v is not None and v>=0 for v in values) else -1
    return tuple(add(i) for i in (2,3,7,8))

