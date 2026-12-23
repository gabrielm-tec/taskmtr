# SPDX-License-Identifier: GPL-3.0-or-later
import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch, Mock
if sys.platform=='win32':
    sys.modules['pwd'] = Mock()
import monitor as m


class Tests(unittest.TestCase):
    def test_reset(self):
        self.assertIsNone(m.delta(2,5,1))
        self.assertIsNone(m.delta(2,None,1))
        self.assertEqual(m.delta(4,4,1),0)

    def test_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            def put(path,text):
                f = p/path
                f.parent.mkdir(exist_ok=True,parents=True)
                f.write_text(text)
            put('meminfo','MemTotal: 100 kB\nMemAvailable: 40 kB')
            put('class/drm/card0/device/gpu_busy_percent','42')
            (p/'block/sda').mkdir(parents=True)
            def sample(n):
                put('stat',f'cpu {100+n} 0 0 {100+n*3} 0 0 0 0\ncpu0 0')
                put('diskstats',f'8 0 sda 0 0 {n} 0 0 0 {2*n} 0 0 {10*n} 0')
                put('net/dev',f'h\nh\neth0: {n} 0 0 0 0 0 0 0 {3*n}')
                put('12/stat','12 (a ) b) S '+'0 '*10+str(n)+' '+'0 '*7+'77 0 2')
                return mon.sample()
            mon = m.Monitor()
            with patch.object(m,'PROC',p),patch.object(m,'SYS',p),patch.object(m.time,'monotonic',side_effect=[1,3]),patch.object(m.os,'sysconf',return_value=4096,create=True),patch.object(m,'username',return_value='test'):
                self.assertIsNone(sample(0)[0]['CPU'][0])
                data,procs = sample(20)
                self.assertEqual(data['CPU'][0],25)
                self.assertEqual(data['Memória'][0],60)
                self.assertEqual(data['Disco · sda'][:2],(5120,10240))
                self.assertEqual(data['Rede · eth0'][:2],(10,30))
                self.assertEqual(data['GPU  · card0'][0],42)
                self.assertEqual(procs[12][:6],('a ) b','test',25,8192,'S',77))

    def test_background_collects_history_without_pid_or_hardware_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'stat').write_text('cpu 20 0 0 80 0 0 0 0\ncpu0 20 0 0 80 0')
            (root/'meminfo').write_text('MemTotal: 100 kB\nMemAvailable: 30 kB')
            (root/'234').mkdir()
            mon=m.Monitor()
            with patch.object(m,'PROC',root),patch.object(m,'SYS',root),patch.object(m,'sample_processes') as scan,patch.object(m,'hardware') as hardware,patch.object(m.time,'monotonic',side_effect=[1,2,3]):
                mon.sample(per_process=False,details=False)
                (root/'stat').write_text('cpu 70 0 0 130 0 0 0 0\ncpu0 70 0 0 130 0')
                data,rows=mon.sample(per_process=False,details=False)
                self.assertIsNone(rows)
                self.assertEqual(mon.process_count,1)
                self.assertEqual(data['CPU'][0],50)
                self.assertEqual(data['Memória'][0],70)
                self.assertEqual(mon.logical,{0:50})
                scan.assert_not_called()
                hardware.assert_not_called()
                scan.return_value=({},set())
                mon.sample(per_process=True,details=True)
                hardware.assert_called_once()
                scan.assert_called_once()

    def test_logical_processors(self):
        old = {('all','cpu0'):100,('idle','cpu0'):20,('all','cpu2'):100,('idle','cpu2'):20}
        data = m.processor_data(['cpu 0','cpu0 105 0 0 95 0','cpu2 180 0 0 20 0','cpu5 100 0 0 0 0','intr 30'],
                                lambda key,v:m.delta(v,old.get(key),1))
        self.assertEqual(data,{0:25,2:100,5:None})

    def test_intel(self):
        with tempfile.TemporaryDirectory() as root, patch.object(m,'SYS',Path(root)):
            card = Path(root)/'class/drm/card1'
            (card/'device').mkdir(parents=True)
            (card/'device/vendor').write_text('0x8086')
            gt = card/'gt/gt0'
            gt.mkdir(parents=True)
            (gt/'rc6_enable').write_text('1')
            (gt/'rc6_residency_ms').write_text('3000')
            (gt/'rps_act_freq_mhz').write_text('400')
            key,value,info = next(m.gpus(False,lambda k,v:m.delta(v,1500,2)))
            self.assertTrue(key.endswith(' · RC6'))
            self.assertEqual(value,25)
            self.assertIn('400 MHz',info)
            (gt/'rc6_enable').write_text('0')
            self.assertIsNone(next(m.gpus(False,lambda k,v:0))[1])

    def test_nvidia(self):
        with patch('subprocess.check_output',return_value='0, RTX, 34, 500, 2048'):
            self.assertIn(('GPU NVIDIA · 0',34,'RTX   VRAM 500 / 2048 MiB'),list(m.gpus(True)))


if __name__=='__main__':
    unittest.main()
