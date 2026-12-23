# SPDX-License-Identifier: GPL-3.0-or-later
"""Per-process byte counters for local Linux TCP sockets.

The offsets below are defined by the stable Linux user ABI, in linux/inet_diag.h,
linux/netlink.h and linux/tcp.h. No endpoint names, addresses or payloads are kept.
"""
import os
import socket
import struct
from collections import defaultdict

NETLINK_SOCK_DIAG=4
SOCK_DIAG_BY_FAMILY=20
NLM_F_REQUEST_DUMP=0x301
NLM_F_DUMP_INTR=0x10
NLMSG_DONE=3
INET_DIAG_INFO=2
# Match the non-listening TCP states used by ss -t.
STATES=0xFFF & ~((1<<10)|(1<<7)|(1<<6))
HEADER=struct.Struct('=IHHII')
ATTR=struct.Struct('=HH')
U32=struct.Struct('=I')
U64=struct.Struct('=Q')


def parse(packet,seq,counters):
    offset=0
    while offset<len(packet):
        size,kind,flags,serial,_=HEADER.unpack_from(packet,offset)
        end=offset+size
        if size<HEADER.size or end>len(packet) or serial!=seq or flags & NLM_F_DUMP_INTR:
            raise ValueError('incomplete socket counters')
        start=offset+HEADER.size
        if kind==NLMSG_DONE:
            if end-start>=4 and U32.unpack_from(packet,start)[0]:
                raise ValueError('socket counter dump failed')
            return True
        if kind!=SOCK_DIAG_BY_FAMILY or end-start<72:
            raise ValueError('unsupported socket counters')
        inode=U32.unpack_from(packet,start+68)[0]
        pos=start+72
        while inode and pos+4<=end:
            length,attr=ATTR.unpack_from(packet,pos)
            if length<4 or pos+length>end:
                raise ValueError('invalid socket attribute')
            if attr==INET_DIAG_INFO:
                if length<212:
                    raise ValueError('missing TCP byte counters')
                rx=U64.unpack_from(packet,pos+4+128)[0]
                tx=U64.unpack_from(packet,pos+4+200)[0]
                counters[inode]=rx+tx
                break
            pos+=(length+3)&~3
        offset=(end+3)&~3
    return False


def counters():
    result={}
    with socket.socket(socket.AF_NETLINK,socket.SOCK_RAW,NETLINK_SOCK_DIAG) as diag:
        diag.settimeout(.35)
        for seq,family in enumerate((socket.AF_INET,socket.AF_INET6),1):
            request=struct.pack('=BBBBI48x',family,socket.IPPROTO_TCP,1<<(INET_DIAG_INFO-1),0,STATES)
            header=HEADER.pack(HEADER.size+len(request),SOCK_DIAG_BY_FAMILY,NLM_F_REQUEST_DUMP,seq,0)
            diag.sendto(header+request,(0,0))
            while True:
                packet,_,flags,source=diag.recvmsg(65536)
                if not packet or flags&socket.MSG_TRUNC or source[0]:
                    raise ValueError('invalid socket dump')
                if parse(packet,seq,result):
                    break
    return result


def owners(pids,values):
    # A descriptor duplicated within one PID counts once. A socket held by
    # several visible processes cannot safely be attributed to any one of them.
    if not values:
        return {}
    wanted={f'socket:[{inode}]':inode for inode in values}
    by_inode={}
    for number in pids:
        path='/proc/'+number+'/fd/'
        try:
            fds=os.listdir(path)
        except OSError:
            continue
        for fd in fds:
            try:
                inode=wanted.get(os.readlink(path+fd))
            except OSError:
                continue
            if inode is not None and by_inode.setdefault(inode,number)!=number:
                by_inode[inode]=None
    return {(int(pid),str(inode)):values[inode] for inode,pid in by_inode.items() if pid}


def snapshot(pids):
    try:
        return owners(pids,counters())
    except (OSError,AttributeError,ValueError,struct.error):
        return None

