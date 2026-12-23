# SPDX-License-Identifier: GPL-3.0-or-later
"""Process operations are confined to short-lived test children."""
import os
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
import desktop
import process_ops as ops
import taskops


def target(pid):
    return (pid,*ops.status(ops.Path('/proc')/str(pid))[:2])


class Policy(unittest.TestCase):
    def test_session_processes(self):
        for name in ('kwin_x11','kwin_wayland','gnome-shell','gnome-session-binary',
                     'plasmashell','cinnamon-session','mate-session','lxqt-session','sway'):
            self.assertTrue(ops.blocked(1234,name),name)
        self.assertFalse(ops.blocked(1234,'kwrite'))

    def test_protected(self):
        self.assertTrue(ops.blocked(1,''))
        self.assertTrue(ops.blocked(os.getpid(),''))
        self.assertTrue(ops.blocked(1234,'xfce4-session'))
        with self.assertRaises(ops.Protected):
            ops.verify(target(os.getpid()))
        for name in ['dbus','xrdp','polkit','ssh','systemd-logind','display-manager']:
            with self.assertRaises(ValueError):
                desktop.change_service(name+'.service','restart','system')

    def test_allowed_units(self):
        with patch.object(desktop,'command') as cmd:
            for scope in ['system','user']:
                for verb in ['start','stop','restart']:
                    desktop.change_service('demo.service',verb,scope)
                    args=cmd.call_args.args[0]
                    self.assertIn('--'+scope,args)
                    self.assertEqual(args[-3:],[verb,'--','demo.service'])
                    self.assertNotIn('sudo',args)
            for unit in ['*.service','wrong.timer','a/b.service']:
                self.assertRaises(ValueError,desktop.change_service,unit,'stop','system')
            self.assertRaises(ValueError,desktop.change_service,'demo.service','enable','system')
            self.assertRaises(ValueError,desktop.change_service,'demo.service','start','bad')

    def test_force_and_stale_pid(self):
        with subprocess.Popen(['sleep','8']) as p:
            try:
                pid,start,uid=target(p.pid)
                for wrong in ((pid,start+1,uid),(pid,start,uid+1)):
                    with self.assertRaises(ProcessLookupError):
                        ops.execute('kill',[wrong])
                self.assertIsNone(p.poll())
                with patch.object(taskops,'elevate',side_effect=AssertionError):
                    ops.execute('kill',[(pid,start,uid)])
                self.assertEqual(p.wait(2),-9)
            finally:
                p.kill()

    def test_tree(self):
        code="import subprocess;p=subprocess.Popen(['sleep','8']);print(p.pid,flush=True);p.wait()"
        with subprocess.Popen([sys.executable,'-c',code],stdout=subprocess.PIPE,text=True) as p:
            try:
                child=int(p.stdout.readline())
                root=target(p.pid)
                tasks=ops.tree(root)
                self.assertEqual([x[0] for x in tasks],[p.pid,child])
                with self.assertRaises(ProcessLookupError):
                    ops.execute('tree',[tasks[1],root])
                self.assertIsNone(p.poll())
                self.assertEqual(ops.execute('tree',tasks),2)
                p.wait(3)
            finally:
                p.kill()

    def test_reject_bad_requests(self):
        t=[target(os.getpid())]
        for op,value in [('shell',None),('nice',-21),('nice',20),('affinity',set()),
                         ('affinity',{-1}),('term',9),('batch',1)]:
            self.assertRaises(ValueError,ops.execute,op,t,value)
        with patch.object(ops.os,'geteuid',return_value=0):
            for args in (['shell','none','2:0:0'],['kill','none','-1:2:0'],['kill','none','2:0']):
                self.assertEqual(ops.main(args),2)
        with patch.object(ops.os,'geteuid',return_value=1000):
            self.assertEqual(ops.main(['kill','none','1:0:0']),2)

    def test_cli_roundtrip(self):
        cases=[('tree',None),('term',None),('kill',None),('nice',-2),('batch',True),('affinity',{0,1})]
        with patch.object(ops.os,'geteuid',return_value=0),patch.object(ops,'execute') as run:
            for op,value in cases:
                targets=[(543210,42,1010)]
                self.assertEqual(ops.main(ops.arguments(op,targets,value)),0)
                run.assert_called_with(op,targets,value)

    def test_cancelled(self):
        from types import SimpleNamespace
        with patch('pathlib.Path.lstat',return_value=SimpleNamespace(st_uid=0,st_mode=0o100755)),patch('subprocess.run') as run:
            run.return_value.returncode=126
            with self.assertRaises(RuntimeError):
                taskops.elevate('nice',[(10,20,30)],1)
            self.assertEqual(run.call_count,1)
            self.assertEqual(run.call_args.args[0][:3],['/usr/bin/pkexec','--disable-internal-agent','/usr/libexec/taskmtr-task'])

