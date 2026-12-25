# SPDX-License-Identifier: GPL-3.0-or-later
"""Run in a private bus under Wayland: TASKMTR_PRIVATE_TEST_BUS=1 dbus-run-session -- python3 check_indicator.py"""
import os
import sys
import tempfile
from pathlib import Path
from taskmtr import Gtk, GLib, Window
from indicator import Gio, WATCH, ITEM, PATH
import preferences

if __name__ == '__main__':
    assert os.getenv('GDK_BACKEND')=='wayland'
    assert os.getenv('TASKMTR_PRIVATE_TEST_BUS')=='1'
    sys.excepthook=lambda *a:(sys.__excepthook__(*a),os._exit(1))
    tmp=tempfile.TemporaryDirectory()
    preferences.FILE=Path(tmp.name)/'preferences.json'
    Window.settings=lambda *_:False
    w=Window()
    bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
    info=Gio.DBusNodeInfo.new_for_xml(f"""
    <node><interface name="{WATCH}">
    <method name="RegisterStatusNotifierItem"><arg type="s"/></method>
    <property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
    </interface></node>""")
    def registered(conn,sender,path,iface,method,args,invocation):
        assert args.unpack()==(PATH,)
        invocation.return_value(GLib.Variant('()',()))
    def prop(*_):
        return GLib.Variant('b',True)
    bus.register_object('/StatusNotifierWatcher',info.interfaces[0],registered,prop,None)
    def verify(conn,result,*_):
        props=conn.call_finish(result).unpack()[0]
        width,height,pixels=props['IconPixmap'][0]
        assert (width,height,len(pixels))==(32,32,4096)
        assert 'CPU' in props['ToolTip'][3]
        print('Graph and tooltip OK')
        w.controls['hide_tray'].set_active(True)
        assert w.tray_minimize.get_visible()
        w.tray_minimize.clicked()
        assert w.hidden_by_tray and not w.get_visible()
        Gio.bus_unown_name(owner)
        GLib.timeout_add(400,restored)
    def restored():
        assert not w.tray.is_embedded() and w.get_visible()
        assert not w.controls['hide_tray'].get_sensitive()
        assert not w.tray_minimize.get_visible()
        assert 'minimize' in w.get_titlebar().get_decoration_layout()
        print('Panel loss OK')
        Gtk.main_quit()
    def read():
        if not w.tray.is_embedded() or not w.history.get('CPU'):
            return True
        w.paint_tray()
        bus.call(bus.get_unique_name(),PATH,'org.freedesktop.DBus.Properties','GetAll',
                 GLib.Variant('(s)',(ITEM,)),None,Gio.DBusCallFlags.NONE,2000,None,verify)
        return False
    def start():
        global owner
        assert not w.tray.is_embedded() and not w.controls['hide_tray'].get_sensitive()
        owner=Gio.bus_own_name_on_connection(bus,WATCH,Gio.BusNameOwnerFlags.DO_NOT_QUEUE,None,None)
        GLib.timeout_add(250,read)
    GLib.timeout_add(500,start)
    GLib.timeout_add_seconds(12,lambda:os._exit(2))
    Gtk.main()
