# SPDX-License-Identifier: GPL-3.0-or-later
"""GTK settings and contextual commands shared by the Task Meter pages."""
import os
from pathlib import Path
from gi.repository import Gtk, Gdk, Gio, GLib
from languages import tr
from pages import PAGE_NAMES, NAME, PID, PATH, TOKEN, RAM, CPU, DISK, NET
import preferences as prefs


def row(spacing=12):
    return Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=spacing)


def style(widget,name):
    widget.get_style_context().add_class(name)
    return widget


def symbol(name,pixels=18):
    image=Gtk.Image.new_from_icon_name(name,Gtk.IconSize.BUTTON)
    image.set_pixel_size(pixels)
    return image


def text(value):
    return Gtk.Label(label=value,xalign=0)


class Controls:
    def init_preferences(self):
        self.prefs=prefs.load()
        self.settings_ready=False
        self.timer=None
        self.controls={}
        self.theme_buttons={}
        self.active_popup=None
        self.portal_scheme=0
        self.apply_theme()
        if 'X11' not in type(self.get_display()).__name__ and os.geteuid()!=0:
            self.watch_appearance()

    def watch_appearance(self):
        # Never start a portal on behalf of a lightweight session.
        try:
            bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        except GLib.Error:
            return
        name='org.freedesktop.portal.Desktop'
        path='/org/freedesktop/portal/desktop'
        iface='org.freedesktop.portal.Settings'
        key=('org.freedesktop.appearance','color-scheme')
        def update(value):
            if value in (0,1,2):
                self.portal_scheme=value
                if self.prefs['theme']=='system':
                    self.apply_theme()
        def changed(conn,sender,obj,interface,signal,args,*_):
            group,setting,value=args.unpack()
            if (group,setting)==key:
                update(value)
        def loaded(conn,result,*_):
            try:
                update(conn.call_finish(result).unpack()[0])
            except GLib.Error:
                pass
        sid=bus.signal_subscribe(name,iface,'SettingChanged',path,None,Gio.DBusSignalFlags.NONE,changed)
        self.connect('destroy',lambda *_:bus.signal_unsubscribe(sid))
        bus.call(name,path,iface,'Read',GLib.Variant('(ss)',key),None,
                 Gio.DBusCallFlags.NO_AUTO_START,2000,None,loaded)

    def apply_theme(self):
        settings=Gtk.Settings.get_default()
        settings.reset_property('gtk-theme-name')
        settings.reset_property('gtk-application-prefer-dark-theme')
        theme=self.prefs['theme']
        if theme=='system' and self.portal_scheme:
            settings.set_property('gtk-application-prefer-dark-theme',self.portal_scheme==1)
        if theme!='system':
            dark=theme=='dark'
            current=settings.get_property('gtk-theme-name')
            settings.set_property('gtk-theme-name',prefs.variant(current,dark))
            settings.set_property('gtk-application-prefer-dark-theme',dark)
        self.queue_draw()

    def option(self,key,value):
        if not self.settings_ready or self.prefs[key]==value:
            return
        self.prefs[key]=value
        if key=='theme':
            self.apply_theme()
        elif key in ('tray','hide_tray'):
            self.tray_refresh()
        elif key=='top':
            self.set_keep_above(value)
        elif key=='speed':
            self.reschedule()
        elif key=='grouped' and self.page()=='tasks':
            self.render()
        elif key=='heat':
            self.render()
        try:
            prefs.save(self.prefs)
        except OSError as exc:
            self.dialog(tr('Preference only valid for this session'),str(exc))

    def reschedule(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
        self.timer=GLib.timeout_add(prefs.SPEEDS[self.prefs['speed']],self.tick)
        if self.metrics:
            self.refresh()

    def build_options(self):
        area=Gtk.ScrolledWindow()
        area.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        self.stack.add_titled(area,'options',tr('Settings'))
        for key in ('top','minimized','grouped','heat','charts','minis','tray','hide_tray'):
            control=Gtk.Switch()
            control.set_active(self.prefs[key])
            control.set_valign(Gtk.Align.CENTER)
            control.connect('notify::active',lambda b,_,k=key:self.option(k,b.get_active()))
            self.controls[key]=control
        self.charts=self.controls['charts']
        self.minis=self.controls['minis']
        for switch in (self.charts,self.minis):
            switch.connect('notify::active',lambda b,_:self.toggle_charts(b))

    def ensure_options(self):
        if self.theme_buttons:
            return
        area=self.stack.get_child_by_name('options')
        outer=style(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9),'options')
        area.add(outer)

        def section(title):
            heading=style(text(title),'section')
            outer.pack_start(heading,False,False,0)

        def line(icon,title,description=None):
            frame=style(row(15),'preferences')
            frame.pack_start(symbol(icon,20),False,False,0)
            words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3)
            words.set_valign(Gtk.Align.CENTER)
            words.add(style(text(title),'option-title'))
            if description:
                hint=style(text(description),'muted')
                hint.set_line_wrap(True)
                hint.set_max_width_chars(51)
                words.add(hint)
            frame.pack_start(words,True,True,0)
            outer.pack_start(frame,False,False,0)
            return frame

        def choice(key,container,values):
            select=Gtk.ComboBoxText()
            for code,caption in values:
                select.append(code,caption)
            select.set_active_id(self.prefs[key])
            select.set_valign(Gtk.Align.CENTER)
            select.set_size_request(205,-1)
            select.connect('changed',lambda c:self.option(key,c.get_active_id()))
            container.pack_end(select,False,False,0)
            self.controls[key]=select

        def switch(key,container):
            container.pack_end(self.controls[key],False,False,0)

        section(tr('Appearance'))
        frame=line('preferences-desktop-theme',tr('App theme'),tr('Applies only to Task Meter.'))
        group=style(row(0),'linked')
        group.set_valign(Gtk.Align.CENTER)
        first=None
        for code,title,icon in [('system',tr('System default'),'video-display-symbolic'),
                                ('light',tr('Light'),'weather-clear-symbolic'),
                                ('dark',tr('Dark'),'weather-clear-night-symbolic')]:
            button=Gtk.RadioButton.new_with_label_from_widget(first,title)
            if first is None:
                first=button
            button.set_mode(False)
            button.set_image(symbol(icon,16))
            button.set_always_show_image(True)
            button.set_active(code==self.prefs['theme'])
            button.connect('toggled',lambda b,k=code:self.option('theme',k) if b.get_active() else None)
            group.add(button)
            self.theme_buttons[code]=button
        frame.pack_end(group,False,False,0)
        self.language_options(line('preferences-desktop-locale',tr('Language')))
        section(tr('General'))
        choice('start',line('go-home-symbolic',tr('Default start page')),
               [(k,PAGE_NAMES[k]) for k in prefs.START_PAGES])
        choice('speed',line('view-refresh-symbolic',tr('Real-time update speed'),
               tr('Use Pause on the toolbar to freeze readings.')),
               [('high',tr('High (0.5 s)')),('normal',tr('Normal (1 s)')),('low',tr('Low (4 s)'))])
        switch('top',line('go-top-symbolic',tr('Always on top')))
        switch('minimized',line('window-minimize-symbolic',tr('Start minimized')))
        from integration import add_settings
        add_settings(self,section,line)
        section(tr('Display'))
        switch('grouped',line('view-list-symbolic',tr('Group processes by app')))
        switch('heat',line('applications-graphics-symbolic',tr('Highlight resource usage')))
        section(tr('Performance graphs'))
        switch('charts',line('utilities-system-monitor-symbolic',tr('Main graph')))
        switch('minis',line('view-list-symbolic',tr('Small graphs in the resource list'),
                          tr('Showing small graphs uses more CPU.')))
        section(tr('Notification area'))
        switch('tray',line('utilities-system-monitor-symbolic',tr('Tray graph'),tr('Blue bars show CPU history. The orange line shows memory usage.')))
        switch('hide_tray',line('window-minimize-symbolic',tr('Hide from taskbar when minimized'),
                               tr('Only available when the tray icon is connected.')))
        section(tr('Hardware'))
        gpu=line('video-display-symbolic',tr('GPU monitoring'))
        config=Gtk.Button(label=tr('Configure NVIDIA integration…'))
        config.connect('clicked',self.settings)
        gpu.pack_end(config,False,False,0)
        end=row()
        end.add(style(text('Task Meter   •   GTK 3   •   Linux'),'muted'))
        reset=Gtk.Button(label=tr('Restore display defaults'))
        reset.connect('clicked',self.reset_display)
        end.pack_end(reset,False,False,0)
        outer.pack_start(end,False,False,8)
        area.show_all()

    def start_controls(self):
        self.menu.set_active(self.prefs['expanded'])
        for t in self.navtext:
            t.set_visible(self.prefs['expanded'])
        self.cores.set_active(self.prefs['logical'])
        self.toggle_charts(self.charts)
        self.menu.connect('toggled',lambda b:self.option('expanded',b.get_active()))
        self.cores.connect('toggled',lambda b:self.option('logical',b.get_active()))
        self.set_keep_above(self.prefs['top'])
        self.settings_ready=True
        self.navigate(self.prefs['start'])
        self.reschedule()
        self.connect('key-press-event',self.shortcut)
        self.tray_setup()
        if self.prefs['minimized']:
            self.iconify()

    def reset_display(self,*_):
        if not self.dialog(tr('Restore display defaults'),tr('Language and GPU settings will be kept.'),tr('Restore')):
            return
        self.theme_buttons['system'].set_active(True)
        for key,widget in self.controls.items():
            if isinstance(widget,Gtk.ComboBoxText):
                widget.set_active_id(prefs.DEFAULT[key])
            else:
                widget.set_active(prefs.DEFAULT[key])
        self.option('hidden',{})
        for page in self.tables:
            self.display_columns(page)
        self.menu.set_active(True)
        self.cores.set_active(False)
        self.pause.set_active(False)

    def shortcut(self,widget,event):
        if event.state & Gdk.ModifierType.CONTROL_MASK and event.keyval in (Gdk.KEY_f,Gdk.KEY_F):
            if self.query.get_visible():
                self.query.grab_focus()
                return True
        if event.state & Gdk.ModifierType.CONTROL_MASK and event.keyval in (Gdk.KEY_n,Gdk.KEY_N):
            self.new_task()
            return True
        if event.keyval==Gdk.KEY_F5:
            if self.page() in ('users','services','startup'):
                self.load_page(self.page())
            if not self.pause.get_active():
                self.tick()
            return True
        return False


    @staticmethod
    def copy(value):
        cb=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(value,-1)
        cb.store()

    def open_folder(self,path):
        try:
            Gio.AppInfo.launch_default_for_uri(Path(path).parent.as_uri(),None)
        except (ValueError,GLib.Error) as exc:
            self.dialog(tr('Operation failed'),str(exc))

    def show_popup(self,menu,widget,event):
        if menu is None:
            return False
        self.active_popup=menu
        menu.show_all()
        if event is not None:
            rect=Gdk.Rectangle()
            rect.x,rect.y=int(event.x),int(event.y)
            rect.width=rect.height=1
            menu.popup_at_rect(event.window,rect,Gdk.Gravity.SOUTH_EAST,Gdk.Gravity.NORTH_WEST,event)
        else:
            menu.popup_at_widget(widget,Gdk.Gravity.CENTER,Gdk.Gravity.NORTH_WEST,None)
        return True

    def display_columns(self,page):
        hidden=self.prefs['hidden'].get(page,[])
        for col in self.tables[page].get_columns():
            col.set_visible(col.get_sort_column_id() not in hidden)

    def column_menu(self,page):
        menu=Popup()
        def toggle(entry,idx):
            values=dict(self.prefs['hidden'])
            hidden=set(values.get(page,[]))
            if entry.get_active():
                hidden.discard(idx)
            else:
                hidden.add(idx)
            values[page]=sorted(hidden)
            self.option('hidden',values)
            self.display_columns(page)
        for col in self.tables[page].get_columns():
            idx=col.get_sort_column_id()
            entry=Gtk.CheckMenuItem(label=col.caption)
            entry.set_active(col.get_visible())
            entry.set_sensitive(idx!=NAME)
            entry.connect('toggled',toggle,idx)
            menu.append(entry)
        return menu

    def header_click(self,button,event,page):
        if event.button!=3 or event.type!=Gdk.EventType.BUTTON_PRESS:
            return False
        return self.show_popup(self.column_menu(page),button,event)

    def table_click(self,view,event):
        if event.button!=3 or event.type!=Gdk.EventType.BUTTON_PRESS:
            return False
        pos=view.get_path_at_pos(int(event.x),int(event.y))
        if not pos:
            view.get_selection().unselect_all()
            return False
        view.grab_focus()
        view.get_selection().select_path(pos[0])
        return self.show_popup(self.table_menu(view),view,event)

    def graph_click(self,widget,event):
        if event.button!=3:
            return False
        if widget is self.listing:
            selected=widget.get_row_at_y(int(event.y))
            if not selected:
                return False
            self.listing.select_row(selected)
        return self.show_popup(self.graph_menu(),widget,event)

    def table_menu(self,view):
        page=self.page()
        item=self.selection()
        if item is None or self.tables.get(page)!=view:
            return None
        model,it=view.get_selection().get_selected()
        snapshot=list(model[it])
        token=snapshot[TOKEN]
        popup=Popup()
        def guarded(action):
            def run():
                if self.page()==page and self.selection()==item:
                    action()
            return run
        def trigger(b):
            popup.add_action(b.get_label(),guarded(b.clicked),b.get_sensitive(),getattr(b,'admin_hint',False))
        if page=='tasks' and item[0]=='group':
            expanded=view.row_expanded(model.get_path(it))
            def expand():
                if token in view.index:
                    path=model.get_path(view.index[token])
                    if expanded:
                        view.collapse_row(path)
                    else:
                        view.expand_row(path,False)
            popup.add_action(tr('Collapse') if expanded else tr('Expand'),guarded(expand))
        if page in ('tasks','users'):
            trigger(self.actions['open'])
        if page in ('tasks','details') and item[0]=='pid':
            trigger(self.finish)
            permitted=self.finish.get_sensitive()
            admin=getattr(self.finish,'admin_hint',False)
            popup.add_action(tr('Force end (SIGKILL)'),guarded(lambda:self.end(operation='kill')),permitted,admin)
            popup.add_action(tr('End process tree'),guarded(lambda:self.end(operation='tree')),permitted,admin)
            popup.separator()
            popup.add_action(self.efficiency.get_label(),guarded(lambda:self.configure_task('batch')),permitted,admin)
            popup.add_action(tr('Set priority'),guarded(lambda:self.configure_task('nice')),permitted,admin or os.geteuid()!=0)
            popup.add_action(tr('Set affinity'),guarded(lambda:self.configure_task('affinity')),permitted,admin)
        if page=='startup':
            trigger(self.actions['toggle'])
        if page=='services':
            for action in ('start','stop','restart'):
                trigger(self.actions[action])
        if page in ('services','users','startup'):
            trigger(self.actions['reload'])
        path=snapshot[PATH]
        if page in ('tasks','details','startup') and path and Path(path).is_absolute():
            popup.add_action(tr('Open file location'),lambda:self.open_folder(path))
        popup.separator()
        if page in ('tasks','details') and item[0]=='pid':
            popup.add_action(tr('Copy PID'),lambda:self.copy(str(snapshot[PID])))
        if page=='services':
            popup.add_action(tr('Copy service name'),lambda:self.copy(item[0]))
        values=[]
        for column in view.get_columns():
            if not column.get_visible():
                continue
            index=column.get_sort_column_id()
            value=snapshot[index]
            if index in (CPU,DISK,NET,RAM):
                value=self.metric_text(index,value)
            elif index==PID and value<0:
                value=''
            values.append(str(value))
        popup.add_action(tr('Copy row'),lambda:self.copy('\t'.join(values)))
        if page=='tasks':
            popup.separator()
            popup.check(tr('Group processes by app'),self.controls['grouped'])
        return popup

    def graph_menu(self):
        if self.key not in self.metrics:
            return None
        popup=Popup()
        if self.key=='CPU':
            popup.check(tr('Logical processors'),self.cores,self.charts.get_active())
        popup.check(tr('Main graph'),self.charts)
        popup.check(tr('Small graphs in the resource list'),self.minis,self.charts.get_active())
        popup.check(tr('Always on top'),self.controls['top'])
        popup.separator()
        popup.add_action(self.pause.get_label(),lambda:self.pause.set_active(not self.pause.get_active()))
        values=[self.heading.get_text(),self.device.get_text()]
        if self.subtitle.get_visible():
            values.append(self.subtitle.get_text())
        values.extend(k.get_text()+'\t'+v.get_text() for cell,k,v in self.cells if cell.get_visible())
        popup.add_action(tr('Copy performance data'),lambda:self.copy('\n'.join(values)))
        return popup


class Popup(Gtk.Menu):
    def __init__(self):
        super().__init__()
        self.get_style_context().add_class('context-menu')

    def add_action(self,title,action,enabled=True,admin=False):
        entry=Gtk.MenuItem(label=title)
        if admin:
            entry.get_accessible().set_name(title)
            caption=entry.get_child()
            entry.remove(caption)
            content=row(8)
            content.pack_start(caption,True,True,0)
            content.add(symbol('security-high-symbolic',16))
            entry.add(content)
            entry.set_tooltip_text(tr('May require administrator authorization.'))
        entry.set_sensitive(enabled)
        entry.connect('activate',lambda *_:action())
        self.append(entry)

    def separator(self):
        self.append(Gtk.SeparatorMenuItem())

    def check(self,title,control,enabled=True):
        entry=Gtk.CheckMenuItem(label=title)
        entry.set_active(control.get_active())
        entry.set_sensitive(enabled)
        entry.connect('toggled',lambda b:control.set_active(b.get_active()))
        self.append(entry)

