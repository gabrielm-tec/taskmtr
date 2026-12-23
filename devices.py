# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional, read-only Linux hardware metadata. Never read raw SMBIOS tables."""
import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from languages import tr

SYS=Path('/sys')


def text(path):
    try:
        return path.read_text(errors='replace').strip()
    except OSError:
        return ''


def properties(path):
    if not path.exists() or SYS not in path.parents:
        return {}
    try:
        data=subprocess.check_output(['/usr/bin/udevadm','info','--query=property',
                                      '--path='+str(path)],stderr=subprocess.DEVNULL,
                                      timeout=.6,text=True,errors='replace')
    except (OSError,subprocess.SubprocessError):
        return {}
    return dict(line.split('=',1) for line in data.splitlines() if '=' in line)


def memory_info(props,edac=()):
    types,formats,speeds,sizes=[],[],[],[]
    for key,value in props.items():
        if not re.fullmatch(r'MEMORY_DEVICE_\d+_TYPE',key):
            continue
        prefix=key[:-4]
        capacity=props.get(prefix+'SIZE','')
        if capacity=='0' or props.get(prefix+'PRESENT')=='0':
            continue
        if re.fullmatch(r'(?:LP)?DDR[1-9]?(?:X|L)?|SDRAM|HBM[1-9]?',value.upper()):
            types.append(value.upper())
        form=props.get(prefix+'FORM_FACTOR','').upper()
        if form in ('DIMM','SODIMM','SO-DIMM','CAMM','CAMM2'):
            formats.append(form)
        speed=props.get(prefix+'CONFIGURED_SPEED_MTS','')
        if speed.isdigit() and 0<int(speed)<65535:
            speeds.append(speed+' MT/s')
        if capacity.isdigit() and int(capacity)>0:
            sizes.append(int(capacity))
    if not types:
        for value in edac:
            match=re.fullmatch(r'(?:UNBUFFERED |REGISTERED |R|U)?((?:LP)?DDR[1-9]?[LX]?)',value.upper())
            if match:
                types.append(match[1])
    kind=' / '.join(dict.fromkeys(types))
    detail=[kind]
    if formats and len(set(formats))==1:
        detail.append(formats[0])
    if len(sizes)>1 and len(set(sizes))==1:
        detail.append(f'{len(sizes)} × {sizes[0]/2**30:g} GiB')
    if speeds and len(set(speeds))==1:
        detail.append(speeds[0])
    return '',kind,' · '.join(filter(None,detail))


@lru_cache(maxsize=1)
def memory():
    edac=(text(p) for p in (SYS/'devices/system/edac/mc').glob('mc*/dimm*/dimm_mem_type'))
    return memory_info(properties(SYS/'devices/virtual/dmi/id'),edac)


def classify(props,parts,network=False,pcie=False,transport=''):
    bus=props.get('ID_BUS','').lower()
    path=props.get('ID_PATH','').lower()
    usb=bus=='usb' or '-usb-' in path or any(re.fullmatch(r'usb\d+',p) for p in parts)
    pci=bus=='pci' or path.startswith('pci-') or any(re.fullmatch(r'[\da-f]{4}:[\da-f]{2}:[\da-f]{2}\.[0-7]',p) for p in parts)
    link='PCIe' if pcie else 'PCI' if pci else ''
    if network:
        if usb:
            return 'USB'
        if any(p.startswith('virtio') for p in parts):
            return 'VirtIO'
        if bus=='sdio' or any(p.startswith('mmc') for p in parts):
            return 'SDIO'
        return link
    sata=props.get('ID_ATA_SATA')=='1'
    nvme=bus=='nvme' or 'nvme' in parts or transport in ('pcie','tcp','rdma','fc','loop')
    sas='-sas-' in path or bus=='sas' or any(p.startswith('end_device-') for p in parts)
    form=props.get('ID_ATA_FORM_FACTOR',props.get('ID_FORM_FACTOR','')).upper()
    if nvme:
        kind='NVMe'
        if transport and transport!='pcie':
            kind+=' / '+transport.upper()
        elif not usb and (pcie or transport=='pcie'):
            kind+=' / PCIe'
    elif sata:
        kind='SATA'
    elif sas:
        kind='SAS'
    elif bus=='ata' or any(re.fullmatch(r'ata\d+',p) for p in parts):
        kind='ATA'
    elif any(p.startswith('virtio') for p in parts):
        kind='VirtIO'
    elif bus=='mmc':
        kind='MMC'
    else:
        kind=''
    if form in ('M.2','M2','M_2'):
        kind=(kind+' M.2').strip()
    if usb:
        return 'USB'+(' / '+kind if kind else '')
    return kind or ('SCSI' if bus=='scsi' and not any(p.startswith('ata') for p in parts) else '')


def disk_medium(props,rotational,kind):
    # ATA reports zero RPM for solid state. USB bridges may report the
    # wrong rotational flag, so prefer explicit data from the drive.
    rpm=props.get('ID_ATA_ROTATION_RATE_RPM','')
    if rpm=='0':
        return 'SSD'
    if rpm.isdigit() and 1025<=int(rpm)<=65534:
        return 'HDD'
    if props.get('ID_CDROM')=='1':
        return ''
    if kind.startswith(('SATA','ATA','SAS','NVMe / PCIe')) or kind=='NVMe':
        return {'0':'SSD','1':'HDD'}.get(rotational,'')
    return ''


@lru_cache(maxsize=128)
def identify(path,network,identity):
    try:
        device=(path/'device').resolve(strict=True)
    except (OSError,RuntimeError):
        return '','','',''
    props=properties(path)
    if not network and not props.get('ID_ATA_SATA'):
        for parent in device.parents:
            if re.fullmatch(r'ata\d+',parent.name):
                link='link'+parent.name[3:]
                if 'Gbps' in text(parent/link/'ata_link'/link/'sata_spd'):
                    props['ID_ATA_SATA']='1'
                break
    pcie=(device/'current_link_width').exists() or (device/'max_link_speed').exists()
    kind=classify(props,device.parts,network,pcie,text(device/'transport'))
    model=props.get('ID_MODEL_FROM_DATABASE') if network else ''
    model=model or props.get('ID_MODEL','').replace('_',' ') or text(device/'model')
    if network and not model and (device/'bInterfaceNumber').exists():
        model=text(device.parent/'product')
    medium='' if network else disk_medium(props,text(path/'queue/rotational'),kind)
    caption=' · '.join(filter(None,(medium,kind)))
    rpm=props.get('ID_ATA_ROTATION_RATE_RPM','')
    subtitle=caption
    if medium=='HDD' and rpm.isdigit():
        subtitle+=' · '+rpm+' RPM'
    return model,caption,subtitle,medium


def detect(root,metrics):
    if root!=SYS:
        return {}
    result={'Memória':(*memory(),'')}
    for key in metrics:
        kind,_,name=key.partition(' · ')
        if kind not in ('Disco','Rede'):
            continue
        network=kind=='Rede'
        path=root/('class/net' if network else 'block')/name
        try:
            inode=path.stat().st_ino
        except (OSError,RuntimeError):
            continue
        result[key]=identify(path,network,inode)
    return result


def summary(nvidia):
    from monitor import Monitor
    system=os.uname()
    try:
        import platform
        distro=platform.freedesktop_os_release().get('PRETTY_NAME','Linux')
    except (AttributeError,OSError,ValueError):
        distro='Linux'
    board=SYS/'class/dmi/id'
    model=' '.join(filter(None,(text(board/'sys_vendor'),text(board/'product_name'))))
    if not model or 'to be filled' in model.lower():
        model=system.machine
    software=[(tr('Operating system'),distro),(tr('Kernel'),system.release+' · '+system.machine)]
    monitor=Monitor()
    monitor.sample(nvidia,per_process=False,details=True)
    details=monitor.details
    info=monitor.devices
    cpu,stats=details['CPU']
    ram=info.get('Memória',('','',''))[2]
    usable=tr('{size} usable').format(size=details['Memória'][0])
    rows=[(tr('Processor'),cpu+' · '+stats[5][1]+' '+tr('Logical processors').lower()),
          (tr('Memory'),' · '.join(filter(None,(usable,ram))))]
    network=[]
    for key,(title,stats) in details.items():
        if key.startswith('Rede'):
            name=key.partition(' · ')[2]
            bus=info.get(key,('','',''))[1]
            if bus:
                medium='Wi-Fi' if name.startswith('wl') else 'Ethernet' if name.startswith(('en','eth')) else name
                network.append(f'{medium} ({bus})')
        if key.startswith('GPU'):
            rows.append(('GPU',title))
        elif key.startswith('Disco'):
            name=key.partition(' · ')[2]
            if name.startswith(('dm-','zram','md')) or not (SYS/'block'/name/'device').exists():
                continue
            bus=info.get(key,('','',''))[1]
            rows.append((tr('Disk')+' '+name,' · '.join(filter(None,(title,stats[0][1],bus)))))
    if network:
        rows.append((tr('Network'),' · '.join(network)))
    return system.nodename,model,software,rows
