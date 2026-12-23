# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import os
import pwd
from languages import tr
from activity import process_io, tcp_rates
import time
from functools import lru_cache

PROC = Path('/proc')
SYS = Path('/sys')


def read(path):
    try:
        return path.read_text(errors='replace').strip()
    except OSError:
        return ''


def size(value):
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB', 'PiB'):
        if value < 1024:
            break
        value /= 1024
    return f'{value:.1f} {unit}'


def delta(now, old, seconds):
    if old is None or seconds <= 0 or now < old:
        return None
    return (now - old) / seconds


def stat(line):
    name = line[line.index('(')+1:line.rindex(')')]
    fields = line[line.rindex(')')+1:].split()
    return name, fields[0], int(fields[11])+int(fields[12]), int(fields[19]), int(fields[21])


@lru_cache(maxsize=512)
def username(uid):
    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:
        return str(uid)


def gpus(nvidia, rate=None):
    for card in sorted((SYS/'class/drm').glob('card[0-9]*')):
        if not card.name[4:].isdigit():
            continue
        dev = card/'device'
        vendor = read(dev/'vendor')
        if nvidia and vendor == '0x10de':
            continue
        label = {'0x1002':'AMD', '0x8086':'Intel', '0x10de':'NVIDIA'}.get(vendor, '')
        busy = read(dev/'gpu_busy_percent')
        used, total = [read(dev/f'mem_info_vram_{k}') for k in ('used','total')]
        info = f'VRAM   {size(int(used))} / {size(int(total))}' if used.isdigit() and total.isdigit() else ''
        if vendor == '0x8086' and not busy.isdigit():
            gt = card/'gt/gt0'
            freq = read(gt/'rps_act_freq_mhz')
            if freq.isdigit():
                info = tr('Current frequency')+f'   {freq} MHz'
            rc6 = read(gt/'rc6_residency_ms')
            if rate and rc6.isdigit() and read(gt/'rc6_enable') not in ('', '0'):
                idle = rate(('rc6',card.name),int(rc6))
                awake = None if idle is None else max(0.,min(100.,100-idle/10))
                yield f'GPU Intel · {card.name} · RC6', awake, (info+'    ' if info else '')+tr('Time outside RC6. GPU load is unavailable.')
                continue
        yield f'GPU {label} · {card.name}', int(busy) if busy.isdigit() else None, info or tr('DRM driver')
    if nvidia:
        try:
            import subprocess
            lines = subprocess.check_output(['/usr/bin/nvidia-smi',
                '--query-gpu=index,name,utilization.gpu,memory.used,memory.total',
                '--format=csv,noheader,nounits'], timeout=2, stderr=subprocess.DEVNULL, text=True).splitlines()
            if not lines:
                raise ValueError
            for line in lines:
                i, name, busy, used, total = map(str.strip, line.split(','))
                yield f'GPU NVIDIA · {i}', int(busy) if busy.isdigit() else None, f'{name}   VRAM {used} / {total} MiB'
        except (OSError, subprocess.SubprocessError, ValueError):
            yield 'GPU NVIDIA', None, tr('Check the driver and nvidia-smi.')


def processor_data(lines, rate):
    logical = {}
    for line in lines:
        if not line.startswith('cpu'):
            continue
        fields = line.split()
        if not fields or not fields[0][3:].isdigit():
            continue
        values = list(map(int, fields[1:9]))
        total = rate(('all',fields[0]),sum(values))
        idle = rate(('idle',fields[0]),sum(values[3:5]))
        logical[int(fields[0][3:])] = 100*max(0,1-idle/total) if total and idle is not None else None
    return logical


def hardware(metrics,mem,logical,count,devices=None):
    records = [dict((k.strip(),v.strip()) for k,v in
               (line.split(':',1) for line in block.splitlines() if ':' in line))
               for block in read(PROC/'cpuinfo').split('\n\n')]
    model = records[0].get('model name',tr('Processor'))
    frequencies = [float(r['cpu MHz']) for r in records if r.get('cpu MHz','').replace('.','',1).isdigit()]
    cores = {(r.get('physical id'),r['core id']) for r in records if 'core id' in r}
    speed = f'{sum(frequencies)/len(frequencies)/1000:.2f} GHz' if frequencies else '—'
    up = read(PROC/'uptime').split()
    seconds = int(float(up[0])) if up else 0
    uptime = f'{seconds//86400}:{seconds//3600%24:02}:{seconds//60%60:02}:{seconds%60:02}'
    threads = read(PROC/'loadavg').split()
    ram = mem['MemTotal']
    details = {
        'CPU': (model, [(tr('Speed'),speed),(tr('Processes'),str(count)),
            (tr('Threads'),threads[3].split('/')[-1] if len(threads)>3 else '—'),
            (tr('Up time'),uptime),(tr('Cores'),str(len(cores) or '—')),
            (tr('Logical processors'),str(len(logical))),(tr('Reported cache'),records[0].get('cache size','—'))]),
        'Memória': (size(ram), [(tr('In use'),size(ram-mem['MemAvailable'])),
            (tr('Available'),size(mem['MemAvailable'])),(tr('Cached'),size(mem.get('Cached',0))),
            (tr('Swap in use'),size(mem.get('SwapTotal',0)-mem.get('SwapFree',0))),
            (tr('Total swap'),size(mem.get('SwapTotal',0))),(tr('Buffers'),size(mem.get('Buffers',0))),
            (tr('Kernel slab'),size(mem.get('Slab',0)))])
    }
    for key,(a,b,info) in metrics.items():
        name = key.partition(' · ')[2].split(' · ')[0]
        if key.startswith('Disco'):
            path = SYS/'block'/name
            media=devices[key][3] if devices and key in devices else ''
            if not media:
                media={'0':tr('Non-rotating'),'1':tr('Rotating')}.get(read(path/'queue/rotational'),'—')
            sectors = read(path/'size')
            details[key] = (read(path/'device/model') or name,[
                (tr('Capacity'),size(int(sectors)*512) if sectors.isdigit() else '—'),
                (tr('Active time'),info.split()[-1] if info else '—'),
                (tr('Type'),media),(tr('Device'),'/dev/'+name),
                (tr('Logical sector'),(read(path/'queue/logical_block_size') or '—')+' B')])
        if key.startswith('Rede'):
            path = SYS/'class/net'/name
            speed = read(path/'speed')
            state = read(path/'operstate')
            details[key] = (name,[(tr('Link'),speed+' Mb/s' if speed.isdigit() else '—'),
                (tr('Status'),{'up':tr('Connected'),'down':tr('Disconnected')}.get(state,state or '—')),
                (tr('Interface'),name),('MTU',read(path/'mtu')+' B'),
                (tr('Received'),size(int(read(path/'statistics/rx_bytes') or 0))),
                (tr('Sent'),size(int(read(path/'statistics/tx_bytes') or 0)))])
        if key.startswith('GPU'):
            path = SYS/'class/drm'/name/'device'
            fields = dict(line.split('=',1) for line in read(path/'uevent').splitlines() if '=' in line)
            title = fields.get('PCI_ID','')
            if title=='8086:1616':
                title = 'Intel HD Graphics 5500'
            stats = []
            for title_,file in [(tr('Frequency'),'rps_act_freq_mhz'),(tr('Maximum'),'rps_max_freq_mhz')]:
                mhz = read(path.parent/'gt/gt0'/file)
                if mhz.isdigit():
                    stats.append((title_,mhz+' MHz'))
            stats += [(tr('Driver'),fields.get('DRIVER','—')),(tr('PCI address'),fields.get('PCI_SLOT_NAME','—'))]
            details[key] = (title or key,stats)
    return details


@lru_cache(maxsize=1)
def native_collector():
    if os.getenv('TASKMTR_COLLECTOR')=='python' or not Path(__file__).with_name('_taskmtr.abi3.so').is_file():
        return None
    try:
        import native
        return native
    except (ImportError,OSError,AttributeError):
        return None


def sample_processes(names,rate,total):
    if PROC==Path('/proc') and (collector:=native_collector()) is not None:
        try:
            return collector.sample(names,rate,total,username)
        except (OSError,ValueError,AttributeError,KeyError,OverflowError):
            pass
    return python_processes(names,rate,total)


def python_processes(names,rate,total):
    # Path construction and decoding happen hundreds of times per refresh.
    # Read stat once, and parse ASCII counters without building a dictionary.
    page=os.sysconf('SC_PAGE_SIZE')
    tcp=tcp_rates(rate,names) if PROC==Path('/proc') else {}
    batch=set()
    rows={}
    prefix=str(PROC)+'/'
    for number in names:
        path=prefix+number
        try:
            with open(path+'/stat','rb',buffering=0) as stream:
                raw=stream.read(4096)
            end=raw.rindex(b')')
            name=raw[raw.index(b'(')+1:end].decode(errors='replace')
            f=raw[end+2:].split()
            pid=int(number)
            if len(f)>38 and f[38]==b'3':
                batch.add(pid)
            start=int(f[19])
            usage=rate((number,start),int(f[11])+int(f[12]))
            percent=100*usage/total if total and usage is not None else -1.
            uid=os.stat(path).st_uid
            try:
                with open(path+'/io','rb',buffering=0) as stream:
                    disk=process_io(stream.read(4096),rate,pid,start)
            except OSError:
                disk=None
            try:
                exe=os.readlink(path+'/exe').encode(errors='replace').decode()
            except OSError:
                exe=''
            rows[pid]=(name,username(uid),percent,max(0,int(f[21])*page),f[0].decode(),start,uid,
                       disk if disk is not None else -1,tcp.get(pid,-1),int(f[1]),int(f[16]),int(f[17]),exe)
        except (OSError,IndexError,ValueError):
            continue
    return rows,batch


class Monitor:
    def __init__(self):
        self.previous = {}
        self.batch=set()
        self.process_count=0
        self.last = None

    def sample(self, nvidia=False, *, per_process=True, details=True):
        now = time.monotonic()
        dt = now-self.last if self.last is not None else 0
        current, metrics, processes = {}, {}, {}

        def rate(key, value):
            current[key] = value
            return delta(value, self.previous.get(key), dt)

        cpu = read(PROC/'stat').splitlines()
        times = list(map(int, cpu[0].split()[1:9]))
        total = rate('ticks', sum(times))
        idle = rate('idle', sum(times[3:5]))
        cores = sum(line.startswith('cpu') for line in cpu)-1
        load = 100*max(0, 1-idle/total) if total and idle is not None else None
        metrics['CPU'] = (load, None, f'{cores} processadores lógicos')
        mem = {k:int(v.split()[0])*1024 for k,v in
               (line.split(':',1) for line in read(PROC/'meminfo').splitlines())}
        ram, avail = mem['MemTotal'], mem['MemAvailable']
        metrics['Memória'] = (100*(ram-avail)/ram, None,
            f'{size(ram-avail)} em uso     {size(avail)} disponíveis     {size(ram)} no total')
        for line in read(PROC/'diskstats').splitlines():
            f = line.split()
            if len(f)<14:
                continue
            name = f[2]
            if name.startswith(('loop','ram')) or not (SYS/'block'/name).exists():
                continue
            key = 'Disco · '+name
            a,b = [rate((key,i),int(f[i])*512) for i in (5,9)]
            busy = rate((key,12), int(f[12]))
            metrics[key] = (a,b, '%.1f%%' % min(100,busy/10) if busy is not None else '')
        for line in read(PROC/'net/dev').splitlines()[2:]:
            name, data = line.rsplit(':',1)
            if name.strip() == 'lo':
                continue
            key = 'Rede · '+name.strip()
            a,b = [rate((key,i),int(data.split()[i])) for i in (0,8)]
            metrics[key] = (a,b,tr('Interface traffic'))
        names=[name for name in os.listdir(PROC) if name.isdigit()]
        self.process_count=len(names)
        if per_process:
            processes,self.batch=sample_processes(names,rate,total)
        else:
            processes=None
        self.full_sample=per_process
        for name,busy,info in gpus(nvidia, rate):
            metrics[name] = (busy,None,info)
        self.logical = processor_data(cpu,rate)
        self.ram = ram
        self.interval = dt
        self.details=None
        self.devices={}
        if details:
            from devices import detect
            metadata=detect(SYS,metrics)
            self.details=hardware(metrics,mem,self.logical,self.process_count,metadata)
            for key,(model,caption,subtitle,medium) in metadata.items():
                self.devices[key]=(model,caption,subtitle)
                if model and key in self.details:
                    self.details[key]=(model,self.details[key][1])
        self.previous, self.last = current, now
        return metrics,processes
