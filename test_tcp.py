# SPDX-License-Identifier: GPL-3.0-or-later
"""Local TCP accounting and fallback tests. No external connections."""
import os
import socket
import subprocess
import unittest
from unittest.mock import patch
import activity
import tcp_linux


class TCP(unittest.TestCase):
    def test_shared(self):
        with patch('os.listdir',return_value=['1','2']),patch('os.readlink',return_value='socket:[42]'):
            self.assertEqual(tcp_linux.owners(['5'],{42:1024}),{(5,'42'):1024})
            self.assertEqual(tcp_linux.owners(['5','6'],{42:1024}),{})

    def test_fallback(self):
        line='pid=22 ino:33 bytes_sent:120 bytes_received:10'
        with patch('tcp_linux.counters',side_effect=PermissionError),patch('subprocess.run') as run:
            run.return_value.stdout=line
            self.assertEqual(activity.tcp_rates(lambda k,n:n,['22']),{22:130})
            run.assert_called_once()

    def test_partial(self):
        with self.assertRaises(ValueError):
            tcp_linux.parse(tcp_linux.HEADER.pack(16,3,16,1,0),1,{})

    def check_local(self,family,host):
        pid=os.getpid()
        def counts():
            result=tcp_linux.snapshot([str(pid)])
            if result is None:
                self.skipTest('Kernel socket diagnostics unavailable')
            return result
        with socket.socket(family) as server,socket.socket(family) as client:
            server.bind((host,0))
            server.listen()
            client.connect(server.getsockname())
            peer,_=server.accept()
            with peer:
                before=counts()
                client.sendall(b'x'*4096)
                self.assertEqual(len(peer.recv(4096,socket.MSG_WAITALL)),4096)
                after=counts()
                self.assertEqual(sum(v-before.get(k,0)==4096 for k,v in after.items()),2)
                if os.access('/usr/bin/ss',os.X_OK):
                    data=subprocess.check_output(['/usr/bin/ss','-H','-O','-tinpe'],text=True,errors='replace')
                    reference={k:v for k,v in activity.tcp_snapshot(data).items() if k[0]==pid}
                    self.assertEqual(after,reference)

    def test_ipv4(self):
        self.check_local(socket.AF_INET,'127.0.0.1')

    @unittest.skipUnless(socket.has_ipv6,'IPv6 unavailable')
    def test_ipv6(self):
        try:
            self.check_local(socket.AF_INET6,'::1')
        except OSError as exc:
            import errno
            if exc.errno in (errno.EAFNOSUPPORT,errno.EADDRNOTAVAIL):
                self.skipTest('IPv6 loopback unavailable')
            raise
