# SPDX-License-Identifier: GPL-3.0-or-later
"""Unprivileged device metadata. Synthetic cases include non-homelab buses."""
import unittest
from unittest.mock import patch
from pathlib import Path
import devices as d


class Devices(unittest.TestCase):
    def test_usb_bridge(self):
        props={'ID_BUS':'ata','ID_ATA_SATA':'1'}
        self.assertEqual(d.classify(props,['pci0000:00','usb3','host0']),'USB / SATA')
        self.assertEqual(d.classify(props,['ata1']),'SATA')
        self.assertEqual(d.classify({},['usb2']),'USB')

    def test_sas_ata_nvme(self):
        self.assertEqual(d.classify({'ID_BUS':'scsi'},['end_device-0:1']),'SAS')
        self.assertEqual(d.classify({},['ata1']),'ATA')
        self.assertEqual(d.classify({},['nvme'],transport='pcie'),'NVMe / PCIe')
        self.assertEqual(d.classify({},['nvme'],transport='tcp'),'NVMe / TCP')
        self.assertEqual(d.classify({'ID_ATA_SATA':'1','ID_FORM_FACTOR':'M.2'},[]),'SATA M.2')
        self.assertNotIn('M.2',d.classify({'ID_BUS':'nvme'},[]))

    def test_disk_medium(self):
        rpm='ID_ATA_ROTATION_RATE_RPM'
        self.assertEqual(d.disk_medium({rpm:'5400'},'0','USB / SATA'),'HDD')
        self.assertEqual(d.disk_medium({rpm:'0'},'1','SATA'),'SSD')
        self.assertEqual(d.disk_medium({},'0','NVMe / PCIe'),'SSD')
        self.assertEqual(d.disk_medium({},'1','SAS'),'HDD')
        self.assertEqual(d.disk_medium({},'0','SATA M.2'),'SSD')
        for bus in ('VirtIO','USB','MMC','NVMe / TCP',''):
            self.assertEqual(d.disk_medium({},'0',bus),'')
        self.assertEqual(d.disk_medium({'ID_CDROM':'1'},'1','SATA'),'')
        self.assertEqual(d.disk_medium({},'','SATA'),'')

    def test_network(self):
        self.assertEqual(d.classify({'ID_BUS':'pci'},[],True,True),'PCIe')
        self.assertEqual(d.classify({'ID_BUS':'pci'},[],True),'PCI')
        self.assertEqual(d.classify({},['0000:00:01.0','usb2'],True),'USB')
        self.assertEqual(d.classify({},['virtual'],True),'')
        self.assertEqual(d.classify({},['0000:00:01.0','virtio0'],True),'VirtIO')

    def test_memory(self):
        self.assertEqual(d.memory_info({}),('','',''))
        self.assertEqual(d.memory_info({},['Unbuffered DDR4'])[1],'DDR4')
        data={'MEMORY_DEVICE_0_TYPE':'DDR5','MEMORY_DEVICE_0_SIZE':str(8*2**30),
              'MEMORY_DEVICE_1_TYPE':'DDR4','MEMORY_DEVICE_1_SIZE':'0'}
        self.assertEqual(d.memory_info(data)[1],'DDR5')
        data.update(MEMORY_DEVICE_1_SIZE=str(8*2**30),MEMORY_DEVICE_1_TYPE='DDR5')
        self.assertIn('2 × 8 GiB',d.memory_info(data)[2])
        self.assertEqual(d.memory_info({'MEMORY_DEVICE_0_TYPE':'LPDDR5X'})[1],'LPDDR5X')

    def test_missing_udev(self):
        with patch('devices.subprocess.check_output',side_effect=FileNotFoundError):
            self.assertEqual(d.properties(Path('/sys/devices')),{})
        self.assertEqual(d.detect(Path('/fake'),{}),{})

    def test_cached_metadata(self):
        d.identify.cache_clear()
        with patch.object(Path,'resolve',return_value=Path('/fake')),patch('devices.properties',return_value={'ID_BUS':'usb'}) as query:
            for inode in (42,42,45):
                self.assertEqual(d.identify(Path('/fake/net'),True,inode)[1],'USB')
            self.assertEqual(query.call_count,2)
        d.identify.cache_clear()
