# SPDX-License-Identifier: GPL-3.0-or-later
"""StatusNotifierItem over the existing GTK session bus, for non-X11 displays."""
from gi.repository import Gio, GLib

WATCH = 'org.kde.StatusNotifierWatcher'
ITEM = 'org.kde.StatusNotifierItem'
PATH = '/StatusNotifierItem'
PROPS = dict(Category='s', Id='s', Title='s', Status='s', IconName='s',
             IconPixmap='a(iiay)', ToolTip='(sa(iiay)ss)', ItemIsMenu='b', Menu='o',
             WindowId='u', AttentionIconName='s', OverlayIconName='s')
XML = '<node><interface name="'+ITEM+'">' + ''.join(
    f'<property name="{key}" type="{sig}" access="read"/>' for key,sig in PROPS.items()
) + ''.join(f'<method name="{m}"><arg type="i"/><arg type="i"/></method>'
            for m in ('Activate','SecondaryActivate','ContextMenu')) + """
<signal name="NewIcon"/><signal name="NewToolTip"/></interface></node>"""


class Indicator:
    def __init__(self, window):
        self.window = window
        self.watch = self.obj = self.subscription = 0
        self.bus = None
        self.ready = self.host = False
        self.generation = 0
        self.data = dict(Category='SystemServices', Id='taskmtr', Title='Task Meter',
                         Status='Active', IconName='utilities-system-monitor',
                         IconPixmap=[], ToolTip=('',[],'Task Meter',''), ItemIsMenu=False,
                         Menu='/NO_DBUSMENU', WindowId=0, AttentionIconName='', OverlayIconName='')

    def set_visible(self, visible):
        if visible and not self.watch:
            self.watch = Gio.bus_watch_name(Gio.BusType.SESSION, WATCH,
                Gio.BusNameWatcherFlags.NONE, self.appeared, self.vanished)
        elif not visible and self.watch:
            Gio.bus_unwatch_name(self.watch)
            self.watch = 0
            self.vanished()

    def vanished(self, *_):
        self.generation += 1
        if self.subscription:
            self.bus.signal_unsubscribe(self.subscription)
        if self.obj:
            self.bus.unregister_object(self.obj)
        self.subscription = self.obj = 0
        self.ready = self.host = False
        self.bus = None
        self.window.tray_state()

    def appeared(self, bus, name, owner):
        if not self.watch:
            return
        self.vanished()
        self.bus = bus
        gen = self.generation
        info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
        self.obj = bus.register_object(PATH, info, self.method, self.prop, None)
        def result(conn, res, kind):
            try:
                value = conn.call_finish(res).unpack()
            except GLib.Error:
                return
            if gen != self.generation:
                return
            if kind == 'host':
                self.host = bool(value[0])
            else:
                self.ready = True
            self.window.tray_state()
        def host_change(conn, sender, path, iface, signal, args, *unused):
            if gen == self.generation and signal in ('StatusNotifierHostRegistered','StatusNotifierHostUnregistered'):
                check_host()
        def check_host():
            bus.call(owner,'/StatusNotifierWatcher','org.freedesktop.DBus.Properties','Get',
                     GLib.Variant('(ss)',(WATCH,'IsStatusNotifierHostRegistered')),GLib.VariantType.new('(v)'),
                     Gio.DBusCallFlags.NONE,3000,None,result,'host')
        self.subscription = bus.signal_subscribe(owner,WATCH,None,'/StatusNotifierWatcher',None,
            Gio.DBusSignalFlags.NONE,host_change)
        check_host()
        bus.call(owner,'/StatusNotifierWatcher',WATCH,'RegisterStatusNotifierItem',
                 GLib.Variant('(s)',(PATH,)),None,Gio.DBusCallFlags.NONE,3000,None,result,'item')

    def method(self, bus, sender, path, interface, name, params, invocation):
        invocation.return_value(GLib.Variant('()',()))
        if name == 'ContextMenu':
            self.window.tray_show()
            self.window.tray_menu(self,0,0)
        elif name in ('Activate','SecondaryActivate'):
            self.window.tray_toggle()

    def prop(self, bus, sender, path, interface, name):
        return GLib.Variant(PROPS[name],self.data[name])

    def is_embedded(self):
        return self.ready and self.host

    def get_size(self):
        return 32

    def set_from_pixbuf(self, pixbuf):
        # SNI expects network-order ARGB, GdkPixbuf supplies RGBA.
        raw = pixbuf.get_pixels()
        pixels = bytearray(len(raw))
        for i in range(4):
            pixels[i::4] = raw[(i+3)%4::4]
        self.data['IconPixmap'] = [(pixbuf.get_width(),pixbuf.get_height(),bytes(pixels))]
        self.data['IconName'] = ''
        self.bus.emit_signal(None,PATH,ITEM,'NewIcon',None)

    def set_tooltip_text(self, text):
        self.data['ToolTip'] = ('',[],'Task Meter',GLib.markup_escape_text(text))
        self.bus.emit_signal(None,PATH,ITEM,'NewToolTip',None)

