# SPDX-License-Identifier: GPL-3.0-or-later
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import activity
import preferences
import languages

try:
    import desktop
except ImportError:
    desktop=None


class Features(unittest.TestCase):
    @unittest.skipIf(desktop is None, 'Requires GLib')
    def test_session_filters(self):
        for env,only,deny,result in [
            ('KDE','KDE;','','yes'), ('KDE','XFCE;','','no'),
            ('ubuntu:GNOME','GNOME;','','yes'), ('GNOME','','GNOME;','no'),
            ('XFCE','','KDE;','yes'), ('MATE','MATE;XFCE;','','yes'),
            ('X-Cinnamon','X-Cinnamon;','','yes'), ('LXQt','','LXQt;','no'),
            ('','','','yes'), ('','XFCE;','','no')]:
            with self.subTest(env=env,only=only),patch.dict(os.environ,XDG_CURRENT_DESKTOP=env):
                self.assertEqual(desktop.visible_in_session(only,deny),result=='yes')

    def test_breeze(self):
        with patch.object(Path,'exists',return_value=True):
            self.assertEqual(preferences.variant('Breeze',True),'Breeze-Dark')
            self.assertEqual(preferences.variant('Breeze-Dark',False),'Breeze')

    def test_locale_priority(self):
        options=['en_US','pt_BR','es']
        for env,expected in [
            ({'LANG':'pt_BR.UTF-8'},'pt_BR'),
            ({'LANG':'pt-BR'},'pt_BR'),
            ({'LANG':'pt_BR','LC_MESSAGES':'es_MX'},'es'),
            ({'LANG':'pt_BR','LC_ALL':'C.UTF-8'},'en_US'),
            ({'LANG':'en_US','LANGUAGE':'es:pt'},'es'),
            ({'LANG':'xx_INVALID!'},'en_US'),({},'en_US')]:
            self.assertEqual(languages.resolve('auto',options,env),expected)
        self.assertEqual(languages.resolve('en_US',options,{'LANG':'pt_BR'}),'en_US')

    def test_preferences(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'options.json'
            self.assertEqual(preferences.load(p),preferences.DEFAULT)
            p.write_text('{')
            self.assertEqual(preferences.load(p),preferences.DEFAULT)
            preferences.save(dict(theme='dark',speed='bad',top='false',start='details',
                                  hidden={'tasks':[0,1,5,77,False]},grouped=False),p)
            data=preferences.load(p)
            self.assertEqual(data['theme'],'dark')
            self.assertEqual(data['speed'],'normal')
            self.assertEqual(data['start'],'details')
            self.assertFalse(data['top'])
            self.assertFalse(data['grouped'])
            self.assertEqual(data['hidden'],{'tasks':[1,5]})

    def test_chart_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'choices.json'
            self.assertTrue(preferences.load(p)['charts'])
            self.assertFalse(preferences.load(p)['minis'])
            for charts,minis in [(True,True),(False,True),(True,False),(False,False)]:
                preferences.save(dict(charts=charts,minis=minis,tray=False),p)
                saved=preferences.load(p)
                self.assertEqual(saved['charts'],charts)
                self.assertEqual(saved['minis'],charts and minis)
                self.assertFalse(saved['tray'])

    def test_catalogs(self):
        self.assertEqual(languages.AVAILABLE['pt_BR'].gettext('Services'),'Serviços')
        self.assertEqual(languages.AVAILABLE['en_US'].gettext('Services'),'Services')
        self.assertEqual(languages.AVAILABLE['pt_BR'].gettext('Missing message'),'Missing message')

    def test_tcp(self):
        text='pid=1,fd=5 ino:188 bytes_sent:120 bytes_received:80\npid=2,fd=3 pid=3,fd=7 ino:201 bytes_sent:4\nino:66 bytes_sent:11'
        self.assertEqual(activity.tcp_snapshot(text),{(1,'188'):200})

    def test_io(self):
        self.assertIsNone(activity.process_io('',None,100,200))
        self.assertEqual(activity.process_io('read_bytes: 31\nwrite_bytes: 22',lambda k,v:v,100,200),53)

    def test_group_missing(self):
        self.assertEqual(activity.aggregate([('a','user',2,1024,None,None,None,1,8),
            ('a','user',7,2048,None,None,None,10,-1)]),(9,3072,11,-1))

    @unittest.skipUnless(desktop,'Requires GLib')
    def test_user_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            directory=root/'etc'/'autostart'
            directory.mkdir(parents=True)
            app=directory/'taskmtr-test.desktop'
            content='[Desktop Entry]\nType=Application\nName=Test\nName[fr]=Essai\nExec=/bin/true\n'
            app.write_text(content)
            with patch.object(desktop.GLib,'get_user_config_dir',return_value=str(root/'home')),patch.object(desktop.GLib,'get_system_config_dirs',return_value=[str(root/'etc')]):
                desktop.set_hidden(app,True)
                items=desktop.startup()
                self.assertEqual(len(items),1)
                self.assertTrue(items[0][1])
                desktop.set_hidden(items[0][2],False)
                self.assertFalse(desktop.startup()[0][1])
                self.assertIn('Name[fr]=Essai',items[0][2].read_text())
                self.assertEqual(app.read_text(),content)

    @unittest.skipUnless(desktop,'Requires GLib')
    def test_service_scope(self):
        with patch.object(desktop,'command') as run:
            desktop.change_service('taskmtr-test.service','restart')
            self.assertIn('--user',run.call_args.args[0])
            self.assertRaises(ValueError,desktop.change_service,'*.service','stop')
            self.assertRaises(ValueError,desktop.change_service,'x.service','disable')
            self.assertEqual(run.call_count,1)

