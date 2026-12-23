# SPDX-License-Identifier: GPL-3.0-or-later
"""Parity with the Python collector, on local disposable resources."""
import os
import socket
import subprocess
import unittest
from unittest.mock import patch
import monitor

native=monitor.native_collector()


class Fallback(unittest.TestCase):
    def test_unavailable(self):
        with patch('monitor.native_collector',return_value=None),patch('monitor.python_processes') as py:
            monitor.sample_processes([],None,None)
            py.assert_called_once()

    def test_failure(self):
        with patch('monitor.native_collector') as loader,patch('monitor.python_processes') as py:
            loader.return_value.sample.side_effect=OSError()
            monitor.sample_processes([],None,None)
            py.assert_called_once()


@unittest.skipUnless(native,'optional Rust collector unavailable')
class Rust(unittest.TestCase):
    def test_bounds(self):
        for args in [(b'123',0),(b'',-1),(b'',1)]:
            with self.assertRaises(ValueError):
                native.scan_v1(*args)

    def test_process(self):
        with subprocess.Popen(['sleep','15']) as p:
            try:
                import time
                time.sleep(.1)
                names=[str(p.pid),'4294967295']
                def rate(key,value):
                    return value
                first=monitor.python_processes(names,rate,100)
                with patch('monitor.python_processes',side_effect=AssertionError):
                    second=monitor.sample_processes(names,rate,100)
                self.assertIn(p.pid,second[0])
                self.assertEqual(first,second)
            finally:
                p.terminate()

    def test_tcp(self):
        with socket.socket() as server,socket.socket() as client:
            server.bind(('127.0.0.1',0))
            server.listen()
            client.connect(server.getsockname())
            peer,_=server.accept()
            with peer:
                pid=str(os.getpid())
                client.sendall(b'x'*2048)
                peer.recv(2048,socket.MSG_WAITALL)
                _,values=native.snapshot([pid])
                self.assertEqual(sorted(values.values()),[2048,2048])
                # A second process inheriting the client socket excludes it.
                with subprocess.Popen(['sleep','15'],pass_fds=(client.fileno(),)) as child:
                    try:
                        _,shared=native.snapshot([pid,str(child.pid)])
                        self.assertEqual(list(shared.values()),[2048])
                    finally:
                        child.terminate()

    def test_delta_keys(self):
        samples=[]
        pid=os.getpid()
        for fn in (monitor.python_processes,monitor.sample_processes):
            keys=set()
            def rate(key,value):
                keys.add(key)
                return None
            rows,_=fn([str(pid)],rate,None)
            self.assertEqual(rows[pid][2],-1)
            samples.append(keys)
        self.assertEqual(*samples)
