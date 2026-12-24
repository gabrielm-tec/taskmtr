# SPDX-License-Identifier: GPL-3.0-or-later
import math
import os
import sys
import threading
from collections import deque
from pathlib import Path
import gi
gi.require_version('Gtk','3.0')
gi.require_version('Gdk','3.0')
gi.require_foreign('cairo')
from gi.repository import Gtk, GLib, GObject, Pango, Gdk
from controls import Controls
from task_ui import TaskTools
from pages import Pages, PAGE_NAMES
from languages import tr
from monitor import Monitor, size, read, PROC

CONFIG = Path(GLib.get_user_config_dir())/'taskmtr'/'gpu'
COLORS = [(.06,.49,.66),(.49,.29,.78),(.27,.60,.10),(.76,.34,.10),(.68,.25,.64)]


def styled(widget,name):
    widget.get_style_context().add_class(name)
    return widget


def truncate(widget):
    widget.set_ellipsize(Pango.EllipsizeMode.END)
    widget.set_width_chars(4)
    return widget


def icon(name,size=19):
    if name != 'taskmtr' and not Gtk.IconTheme.get_default().has_icon(name):
        alternative={'system-run-symbolic':'system-run','system-users-symbolic':'system-users',
                     'view-grid-symbolic':'view-grid','preferences-system-symbolic':'preferences-system',
                     'emblem-system-symbolic':'preferences-other'}
        name = alternative.get(name,'utilities-system-monitor')
    image = Gtk.Image.new_from_icon_name(name,Gtk.IconSize.BUTTON)
    image.set_pixel_size(size)
    return image


def box(vertical=False, space=10):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,spacing=space)


def scroll(widget):
    view = Gtk.ScrolledWindow()
    view.add(widget)
    return view


def label(text=''):
    return Gtk.Label(label=text,xalign=0,selectable=False)


def button(text, action):
    b = Gtk.Button(label=text)
    b.connect('clicked',action)
    return b


def category(key):
    return ['CPU','Memória','Disco','Rede','GPU'].index(key.split()[0])


def amount(value, io=False):
    if value is None:
        return '—'
    return size(value)+'/s' if io else f'{value:.1f}%'


VERSION = '0.1.0-beta.1'


class Window(Gtk.Window, Pages, Controls, TaskTools):
    def __init__(self):
        super().__init__(title=tr('Task Meter — Task Manager'))
        # A source checkout or per-user install also carries its own app icon.
        icons=Path(__file__).resolve().parent/'icons'
        if icons.is_dir():
            theme=Gtk.IconTheme.get_default()
            if str(icons) not in theme.get_search_path():
                theme.prepend_search_path(str(icons))
        self.set_icon_name('taskmtr')
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect('destroy',lambda *_: Gtk.main_quit())
        self.monitor = Monitor()
        self.busy = False
        self.ready=False
        self.pending=False
        self.details={}
        self.devices={}
        self.about_loading=False
        self.process_count=0
        self.wake=threading.Event()
        threading.Thread(target=self.collect,daemon=True).start()
        self.nvidia = read(CONFIG)=='sim' and '--smoke' not in sys.argv
        self.history, self.cards = {}, {}
        self.key = 'CPU'
        self.logical = {}
        self.metrics = {}
        self.nav = {}
        self.navtext = []
        self.init_preferences()
        self.style()
        self.set_default_size(1210,754)
        title = Gtk.HeaderBar(show_close_button=True)
        title.set_title('Task Meter')
        self.set_titlebar(title)
        title.set_decoration_layout(':minimize,maximize,close')
        title.pack_start(icon('taskmtr',22))
        title.pack_start(styled(label('Task Meter'),'brand'))
        self.query = Gtk.SearchEntry(placeholder_text=tr('Search by name, user or PID'))
        self.query.set_size_request(340,-1)
        title.set_custom_title(self.query)
        shell = box(False,0)
        layout = box(True,0)
        self.add(layout)
        self.admin_banner = None
        if os.geteuid() == 0:
            self.admin_banner = styled(box(False,16),'root-warning')
            self.admin_banner.pack_start(icon('dialog-warning-symbolic',42),False,False,0)
            message = box(True,4)
            message.pack_start(styled(label(tr('Administrator mode (root)')),'root-title'),False,False,0)
            detail = label(tr('Changes can affect all users. New tasks will also run as root.'))
            detail.set_line_wrap(True)
            message.pack_start(detail,False,False,0)
            self.admin_banner.pack_start(message,True,True,0)
            layout.pack_start(self.admin_banner,False,False,0)
        layout.pack_start(shell,True,True,0)
        rail = styled(box(True,5),'rail')
        shell.pack_start(rail,False,False,0)
        self.menu = Gtk.ToggleButton()
        self.menu.add(icon('open-menu-symbolic'))
        self.menu.set_tooltip_text(tr('Expand navigation'))
        self.menu.connect('toggled',lambda b:[t.set_visible(b.get_active()) for t in self.navtext])
        rail.pack_start(styled(self.menu,'route'),False,False,0)
        routes={'tasks':'view-list-symbolic','performance':'utilities-system-monitor-symbolic',
                'startup':'system-run-symbolic','users':'system-users-symbolic',
                'details':'view-grid-symbolic','services':'preferences-system-symbolic',
                'about':'help-about-symbolic','options':'emblem-system-symbolic'}
        for page,name in routes.items():
            title_=tr('About') if page=='about' else PAGE_NAMES[page]
            item = styled(Gtk.Button(),'route')
            row = box()
            row.add(icon(name))
            text = label(title_)
            self.navtext.append(text)
            row.add(text)
            item.add(row)
            item.set_tooltip_text(title_)
            if page=='about':
                self.about_button=item
            item.connect('clicked',lambda b,p=page:self.navigate(p))
            self.nav[page] = item
            (rail.pack_end if page in ('options','about') else rail.pack_start)(item,False,False,0)
        main = styled(box(True,0),'surface')
        shell.pack_start(main,True,True,0)
        bar = styled(box(False,4),'toolbar')
        self.page_title = styled(label(),'page')
        bar.pack_start(self.page_title,True,True,0)
        self.status = styled(label(tr('Collecting…')),'muted')
        bar.add(self.status)
        self.run_button=styled(button(tr('Run new task'),self.new_task),'action')
        self.run_button.set_image(icon('list-add-symbolic',16))
        self.run_button.set_always_show_image(True)
        bar.add(self.run_button)
        self.efficiency=styled(button(tr('Efficiency mode'),lambda *_:self.configure_task('batch')),'action')
        self.efficiency.set_image(icon('battery-good-symbolic',16))
        self.efficiency.set_always_show_image(True)
        bar.add(self.efficiency)
        self.run_button.set_tooltip_text(tr('Run new task')+'  ·  Ctrl+N')
        self.pause = Gtk.ToggleButton()
        self.pause.connect('toggled',self.pause_changed)
        self.pause_changed(self.pause)
        bar.add(styled(self.pause,'action'))
        self.cores = Gtk.ToggleButton(label=tr('Logical processors'))
        self.cores.connect('toggled',lambda *_:self.refresh() if self.metrics else None)
        bar.add(styled(self.cores,'action'))
        self.finish = styled(button(tr('End task'),self.end),'action')
        self.finish.set_image(icon('process-stop-symbolic',16))
        self.finish.set_always_show_image(True)
        bar.add(self.finish)
        main.pack_start(bar,False,False,0)
        self.stack = Gtk.Stack()
        main.pack_start(self.stack,True,True,0)
        panel = box(False,0)
        self.stack.add_titled(panel,'performance',tr('Performance'))
        self.plot=None
        self.focus_filter=None
        self.setup_pages(bar)
        self.build_options()
        title.show_all()
        layout.show_all()
        self.start_controls()
        self.show()
        self.ready=True
        self.connect('map',lambda *_:self.request_sample())
        self.connect('window-state-event',self.state_change)
        if not CONFIG.exists() and '--smoke' not in sys.argv:
            GLib.idle_add(self.settings)
        self.tick()

    def open_summary(self):
        if not self.stack.get_child_by_name('about'):
            area=Gtk.ScrolledWindow()
            area.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
            self.stack.add_titled(area,'about',tr('About'))
            outer=styled(box(True,12),'options')
            area.add(outer)
            app=styled(box(True,12),'preferences')
            banner=box(False,18)
            banner.add(icon('taskmtr',64))
            intro=box(True,4)
            title=box(False,12)
            title.add(styled(label('Task Meter'),'hero'))
            self.about_version=styled(label(VERSION),'muted')
            self.about_version.set_selectable(True)
            title.add(self.about_version)
            intro.add(title)
            intro.add(label(tr('Linux task manager')))
            intro.add(styled(label(tr('GNU GPL version 3 or later')),'muted'))
            banner.pack_start(intro,True,True,0)
            app.add(banner)
            app.add(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
            self.credits=Gtk.Expander(label=tr('Credits and libraries'))
            credits=box(True,8)
            credits.set_margin_top(10)
            credits.set_margin_start(18)
            for caption,values in (
                (tr('Interface and graphics'),[
                    'GTK 3 · GDK · GLib · GIO · Pango · PyGObject — GNOME',
                    'Cairo · Pycairo — Cairo Project',
                    tr('Icons from the current desktop theme')]),
                (tr('Runtime and data collection'),[
                    'Python — Python Software Foundation · Rust — Rust Project',
                    'Linux — procfs · sysfs · NETLINK_SOCK_DIAG',
                    'GNU gettext · iproute2 · systemd',tr('Optional GPU tool — NVIDIA nvidia-smi')])):
                credits.add(styled(label(caption),'brand'))
                content=label('\n'.join(values))
                content.set_selectable(True)
                content.set_line_wrap(True)
                content.set_max_width_chars(56)
                credits.add(content)
            self.credits.add(credits)
            app.add(self.credits)
            outer.add(app)
            self.about_loading_label=styled(label(tr('Loading…')),'muted')
            outer.add(self.about_loading_label)
            self.summary_body=box(True,10)
            outer.add(self.summary_body)
            area.show_all()
        if self.about_loading:
            return
        self.about_loading=True
        nvidia=self.nvidia
        def load():
            from devices import summary
            try:
                data=summary(nvidia)
            except (OSError,ValueError,KeyError,IndexError):
                data=(os.uname().nodename,tr('Collection failed'),[],[])
            GLib.idle_add(self.show_summary,data)
        threading.Thread(target=load,daemon=True).start()

    def show_summary(self,data):
        self.about_loading=False
        host,model,software,hardware=data
        self.about_loading_label.hide()
        software=[(tr('Computer'),host+' · '+model)]+software
        body=self.summary_body
        for child in body.get_children():
            child.destroy()
        for title,rows in ((tr('System'),software),(tr('Hardware'),hardware)):
            if not rows:
                continue
            body.add(styled(label(title),'section'))
            panel=styled(box(True,10),'preferences')
            body.add(panel)
            for i,(caption,value) in enumerate(rows):
                if i:
                    panel.add(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
                line=box(False,18)
                key=styled(label(caption),'muted')
                key.set_width_chars(19)
                key.set_valign(Gtk.Align.START)
                line.add(key)
                field=label(value)
                field.set_selectable(True)
                field.set_line_wrap(True)
                field.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                field.set_max_width_chars(58)
                line.pack_start(field,True,True,0)
                panel.add(line)
        body.show_all()

    def ensure_performance(self):
        if self.plot is not None:
            return
        panel=self.stack.get_child_by_name('performance')
        self.listing = styled(Gtk.ListBox(),'devices')
        self.listing.connect('row-selected',self.choose)
        side = scroll(self.listing)
        side.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        side.set_size_request(244,-1)
        panel.pack_start(side,False,False,0)
        detail = styled(box(True,6),'detail')
        panel.pack_start(detail,True,True,0)
        line = box()
        self.heading = styled(label(),'hero')
        self.device = styled(truncate(label()),'device')
        self.device.set_xalign(1)
        self.device.set_line_wrap(True)
        self.device.set_lines(2)
        self.device.set_justify(Gtk.Justification.RIGHT)
        line.add(self.heading)
        model=box(True,2)
        self.subtitle=styled(truncate(label()),'muted')
        self.subtitle.set_xalign(1)
        self.subtitle.set_no_show_all(True)
        model.add(self.device)
        model.add(self.subtitle)
        line.pack_start(model,True,True,0)
        detail.pack_start(line,False,False,0)
        self.plot = box(True,4)
        detail.pack_start(self.plot,True,True,0)
        top = box()
        self.axis = styled(label(),'muted')
        top.pack_start(self.axis,True,True,0)
        self.scale = styled(label(),'muted')
        top.add(self.scale)
        self.plot.pack_start(top,False,False,0)
        self.graph = Gtk.DrawingArea()
        self.graph.set_size_request(305,160)
        self.graph.connect('draw',self.draw)
        self.plot.pack_start(self.graph,True,True,0)
        bottom = box()
        self.duration = styled(label(),'muted')
        bottom.pack_start(self.duration,True,True,0)
        bottom.add(styled(label('0'),'muted'))
        self.plot.pack_start(bottom,False,False,0)
        self.stats = Gtk.Grid(column_spacing=22,row_spacing=12)
        self.stats.set_margin_top(12)
        self.cells = []
        for idx in range(8):
            cell = box(True,2)
            caption = styled(label(),'caption')
            value = styled(truncate(label()),'number' if idx<4 else 'small-number')
            cell.add(caption)
            cell.add(value)
            cell.set_hexpand(True)
            self.stats.attach(cell,idx%4,idx//4,1,1)
            self.cells.append((cell,caption,value))
        self.stats.set_column_homogeneous(True)
        detail.pack_start(self.stats,False,False,0)
        self.info = styled(label(),'muted')
        self.info.set_line_wrap(True)
        self.info.set_max_width_chars(60)
        detail.pack_start(self.info,False,False,0)
        self.graph.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.graph.set_can_focus(True)
        self.graph.connect('button-press-event',self.graph_click)
        self.graph.connect('popup-menu',lambda g:self.show_popup(self.graph_menu(),g,None))
        self.listing.connect('button-press-event',self.graph_click)
        panel.show_all()
        self.plot.set_visible(self.charts.get_active())

    def style(self):
        provider = Gtk.CssProvider()
        provider.load_from_data(b"""
        headerbar { min-height: 46px; padding: 2px 12px; background: @theme_bg_color; box-shadow:none; }
        headerbar entry { border-radius:7px; padding:3px 10px; }
        .rail { padding: 10px 7px; background:@theme_bg_color; }
        .surface, .devices, .devices row, .devices viewport { background:@theme_base_color; color:@theme_text_color; }
        .surface { border:1px solid alpha(@theme_fg_color,.11); border-radius:9px 0 0 0; }
        .toolbar { padding:10px 14px; border-bottom:1px solid alpha(@theme_fg_color,.12); }
        button.action:disabled { color:alpha(@theme_fg_color,.38); }
        .options { padding: 10px 30px 22px 30px; background: @theme_bg_color; }
        .section { font-weight:600; margin:10px 0 1px 2px; font-size:15px; }
        .option-title { font-size:14px; }
        .context-menu { padding:5px; border-radius:8px; }
        .context-menu menuitem { padding:7px 12px; border-radius:5px; }
        .linked button:checked { background:alpha(@theme_selected_bg_color,.23); color:@theme_fg_color; box-shadow:inset 0 -3px #1687c9; }
        .preferences { background:@theme_base_color; border-radius:8px; padding:12px 17px; min-height:36px; border:1px solid alpha(@theme_fg_color,.13); }
        .root-warning { background:#ac1327; padding:16px 24px; }
        .root-warning label, .root-warning image { color:white; font-size:14px; text-shadow:none; }
        .root-warning label.root-title { font-size:21px; font-weight:bold; }
        .brand { font-weight:500; }
        .page { font-size:16px; font-weight:600; }
        .hero { font-size:30px; font-weight:500; }
        .device { font-size:16px; }
        .detail { padding:22px 28px 20px 16px; }
        .muted, .caption { color:alpha(@theme_text_color,.74); font-size:12px; }
        .number { font-size:21px; font-weight:400; }
        .small-number { font-size:16px; }
        button.route, button.action { background:transparent; border:0; box-shadow:none; color:@theme_fg_color; padding:5px 10px; border-radius:6px; }
        button.action { padding:5px 7px; }
        button.route { min-height:30px; min-width:22px; }
        button.route:hover, button.action:hover, .devices row:hover { background:alpha(@theme_fg_color,.06); }
        button.route.current, button.action:checked { background:alpha(@theme_selected_bg_color,.13); box-shadow: inset 3px 0 #1687c9; }
        .devices { padding:10px 7px; }
        .devices row { padding:10px; border-radius:6px; margin:1px 0; }
        .devices row:selected { background:alpha(@theme_fg_color,.09); color:@theme_text_color; }
        .devices row:selected label { color:@theme_text_color; }
        .resource { font-size:15px; font-weight:500; }
        treeview.view { -GtkTreeView-vertical-separator:10; -GtkTreeView-horizontal-separator:14; }
        treeview header button { padding:8px; }
        """)
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(),provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def pause_changed(self,b):
        self.paint_tray()
        if self.ready and not b.get_active():
            self.request_sample()
        b.set_label(tr('Resume') if b.get_active() else tr('Pause'))
        b.set_image(icon('media-playback-start-symbolic' if b.get_active() else 'media-playback-pause-symbolic',15))
        b.set_always_show_image(True)

    def toggle_charts(self,b):
        large=self.charts.get_active()
        self.minis.set_sensitive(large)
        if not large and self.minis.get_active():
            self.minis.set_active(False)
        if self.plot is None:
            return
        self.plot.set_visible(large)
        for row in self.cards.values():
            row.mini.set_visible(large and self.minis.get_active())
            row.symbol.set_visible(not (large and self.minis.get_active()))
        self.refresh()

    def navigate(self,page,keep=False):
        if page=='performance':
            self.ensure_performance()
        if page=='about':
            self.open_summary()
        self.ensure_table(page)
        if page=='options':
            self.ensure_options()
        if not keep:
            self.focus_filter=None
        if self.page()!=page or page=='details' and not keep:
            self.query.set_text('')
        self.query.set_visible(page not in ('options','about'))
        self.query.set_placeholder_text(tr('Search {page}').format(page=PAGE_NAMES[page] if page in self.tables else PAGE_NAMES['tasks']))
        self.stack.set_visible_child_name(page)
        self.page_title.set_text(self.nav[page].get_tooltip_text())
        for key,b in self.nav.items():
            ctx = b.get_style_context()
            (ctx.add_class if key==page else ctx.remove_class)('current')
        self.run_button.set_visible(page in ('tasks','details','performance'))
        self.finish.set_visible(page=='tasks')
        self.cores.set_visible(page=='performance' and self.key=='CPU' and self.charts.get_active())
        self.pause.set_visible(page not in ('options','startup','about'))
        self.status.set_visible(page not in ('options','about'))
        if page in ('services','startup','users'):
            self.load_page(page)
        if page=='performance':
            self.status.set_text(tr('Processes: {count}').format(count=self.process_count))
        self.sync_actions()
        self.render()
        if self.ready and page in ('performance','tasks','details','users'):
            self.request_sample()


    def dialog(self,title,message,ok=None,off=False):
        d = Gtk.MessageDialog(transient_for=self,modal=True,text=title,
            message_type=Gtk.MessageType.QUESTION if ok else Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.NONE)
        d.add_button(tr('Cancel') if ok else tr('Close'),Gtk.ResponseType.CANCEL if ok else Gtk.ResponseType.CLOSE)
        if off and ok:
            d.get_widget_for_response(Gtk.ResponseType.CANCEL).set_label(tr('Use kernel only'))
        d.format_secondary_text(message)
        if ok:
            d.add_button(ok,Gtk.ResponseType.OK)
            d.set_default_response(Gtk.ResponseType.CANCEL)
        response = d.run()
        d.destroy()
        return response==Gtk.ResponseType.OK

    def settings(self,*_):
        available = os.access('/usr/bin/nvidia-smi',os.X_OK)
        message = tr('Task Meter reads kernel counters. For NVIDIA it can also query the proprietary driver tool on each refresh. Nothing will be downloaded.')+' '
        if available:
            message += tr('Choose the data source.')
        else:
            message += tr('nvidia-smi was not found. Review the driver terms in your distribution’s driver manager. Return to Settings after installation.')
        self.nvidia = self.dialog(tr('Use nvidia-smi?'),message,tr('Enable') if available else None,True)
        try:
            CONFIG.parent.mkdir(parents=True,exist_ok=True)
            CONFIG.write_text('sim' if self.nvidia else 'não')
        except OSError as e:
            self.dialog(tr('Preference only valid for this session'),str(e))
        return False

    def end(self,*_,operation='term'):
        import taskops
        item=self.selection()
        if not item or item[0]!='pid':
            return
        try:
            targets=taskops.targets_for(item,operation)
        except (OSError,ValueError,IndexError) as exc:
            self.dialog(tr('Action unavailable'),taskops.explain(exc))
            return
        actions={'term':tr('Send SIGTERM'),'kill':tr('Force end (SIGKILL)'),
                 'tree':tr('End process tree')}
        warning=tr('Unsaved data may be lost.')
        if operation=='kill':
            warning=tr('The process will stop immediately without saving data.')
        if operation=='tree':
            warning=tr('Send SIGTERM to {count} processes, including the selected process and its visible descendants?').format(count=len(targets))+' '+warning
        title=tr('End {name} ({pid})?').format(name=item[4],pid=item[1])
        if self.dialog(title,warning,actions[operation]):
            self.perform(item,operation,targets,None,actions[operation])

    def visible_page(self):
        if not self.get_mapped() or self.get_window().get_state() & Gdk.WindowState.ICONIFIED:
            return None
        return self.page()

    def state_change(self,widget,event):
        if event.changed_mask & Gdk.WindowState.ICONIFIED and not event.new_window_state & Gdk.WindowState.ICONIFIED:
            self.request_sample()
        return False

    def request_sample(self):
        if self.busy:
            self.pending=True
        else:
            self.tick()

    def tick(self):
        if not self.busy and not self.pause.get_active():
            self.busy=True
            self.pending=False
            self.job=(self.nvidia,self.visible_page())
            self.wake.set()
        return True

    def collect(self):
        # A single worker, with GTK reads and writes confined to the main loop.
        while True:
            self.wake.wait()
            self.wake.clear()
            nvidia,page=self.job
            try:
                data=self.monitor.sample(nvidia,per_process=page in ('tasks','details','users'),
                                         details=page=='performance')
            except Exception as e:
                data=str(e)
            GLib.idle_add(self.update_data,data)

    def flush_pending(self):
        if self.pending:
            self.tick()
        return False

    def update_data(self,data):
        self.busy = False
        if self.pending:
            GLib.idle_add(self.flush_pending)
        if isinstance(data,str):
            self.status.set_text(tr('Collection failed'))
            self.status.set_tooltip_text(data)
            return
        if self.pause.get_active():
            return
        self.metrics,procs = data
        self.ram = self.monitor.ram
        page=self.visible_page()
        self.process_count=self.monitor.process_count
        if procs is not None:
            self.processes=procs
            if page in ('tasks','details','users'):
                self.render()
        if self.monitor.details is not None:
            self.details=self.monitor.details
            self.devices=self.monitor.devices
        self.interval=self.monitor.interval
        logical = self.monitor.logical
        for i in self.logical.keys()-logical.keys():
            self.logical.pop(i)
        for i,v in logical.items():
            if i not in self.logical:
                self.logical[i]=deque(maxlen=60)
            self.logical[i].append((v,None))
        for key in self.history.keys()-self.metrics.keys():
            self.history.pop(key)
        for key,(a,b,_) in self.metrics.items():
            if key not in self.history:
                self.history[key]=deque(maxlen=60)
            self.history[key].append((a,b))
        self.paint_tray()
        if '--smoke' in sys.argv and len(self.history['CPU'])==2:
            self.navigate('performance')
            GLib.timeout_add(500,Gtk.main_quit)
        if page!='performance' or self.monitor.details is None:
            return
        self.status.set_text(tr('Processes: {count}').format(count=self.process_count))
        for key in self.cards.keys()-self.metrics.keys():
            self.cards.pop(key).destroy()
        for key,(a,b,_) in self.metrics.items():
            kind = category(key)
            if key not in self.cards:
                row = Gtk.ListBoxRow()
                row.key = key
                item = box(False,12)
                row.mini = Gtk.DrawingArea()
                row.mini.set_size_request(72,46)
                row.mini.connect('draw',self.draw,key)
                row.symbol=icon(['computer','media-flash','drive-harddisk','network-wired','video-display'][kind],24)
                if kind==3 and ' · wl' in key:
                    row.symbol=icon('network-wireless',24)
                item.pack_start(row.symbol,False,False,5)
                item.pack_start(row.mini,False,False,0)
                text = box(True,2)
                text.set_valign(Gtk.Align.CENTER)
                row.title = styled(truncate(label()),'resource')
                row.title.set_line_wrap(True)
                row.title.set_lines(2)
                row.title.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                row.summary = styled(truncate(label()),'muted')
                text.add(row.title)
                text.add(row.summary)
                item.pack_start(text,True,True,0)
                row.add(item)
                self.cards[key] = row
                self.listing.add(row)
                row.show_all()
                mini=self.charts.get_active() and self.minis.get_active()
                row.mini.set_visible(mini)
                row.symbol.set_visible(not mini)
            row = self.cards[key]
            title = self.resource_name(key)
            if kind==3:
                title = title.partition(' (')[0]
                peers = [k for k in self.metrics if k.startswith('Rede') and self.resource_name(k).partition(' (')[0]==title]
                if len(peers)>1:
                    title += ' '+str(peers.index(key)+1)
            bus=self.devices.get(key,('','',''))[1]
            if bus:
                title+=('\n' if kind==2 and ' · ' in bus else ' ')+'('+bus+')'
            summary = amount(a)
            if kind==0:
                summary += '   '+self.details[key][1][0][1]
            elif kind==1:
                summary = f'{self.ram*a/100/2**30:.1f}/{self.ram/2**30:.1f} GiB ({a:.0f}%)'
            elif kind==2:
                summary = self.details[key][1][1][1]+'   '+(amount(a+b,True) if None not in (a,b) else '—')
            elif kind==3:
                summary = tr('Disconnected') if self.details[key][1][1][1]==tr('Disconnected') else amount(a+b,True) if None not in (a,b) else '—'
            elif key.endswith(' · RC6'):
                summary = tr('Outside RC6')+'   '+summary
            identifier=key.partition(' · ')[2] if kind==3 else ''
            tip='  •  '.join(dict.fromkeys(filter(None,(title,identifier,self.details[key][0]))))+'\n'+summary
            if row.title.get_text()!=title:
                if kind==2 and '\n' in title:
                    disk,connection=map(GLib.markup_escape_text,title.split('\n',1))
                    row.title.set_markup(f'{disk}\n<span size="small">{connection}</span>')
                else:
                    row.title.set_text(title)
            if row.summary.get_text()!=summary:
                row.summary.set_text(summary)
            if getattr(row,'last_hint',None)!=tip:
                row.last_hint=tip
                row.set_tooltip_text(tip)
            if row.mini.get_visible():
                row.mini.queue_draw()
        if self.key not in self.cards:
            self.key = 'CPU'
        if self.listing.get_selected_row()!=self.cards[self.key]:
            self.listing.select_row(self.cards[self.key])
        self.refresh()
    def resource_name(self,key):
        name = key.partition(' · ')[2].split(' · ')[0]
        if key.startswith('Rede'):
            prefix = 'Wi-Fi' if name.startswith('wl') else 'Ethernet' if name.startswith(('en','eth')) else tr('Network')
            return prefix+' ('+name+')'
        if key.startswith('Disco'):
            return tr('Disk')+' '+name
        if key.startswith('GPU'):
            return key.split(' · ')[0]+' ('+name+')' if name else key
        return tr('Memory') if key=='Memória' else key

    def choose(self,listing,row):
        if row and row.key in self.metrics and row.key in self.details:
            self.key = row.key
            self.refresh()

    def limit(self,key):
        if category(key) not in (2,3):
            return 100
        high = max([1024]+[v for pair in self.history[key] for v in pair if v is not None])
        return 2**math.ceil(math.log2(high))

    def refresh(self):
        if self.key not in self.metrics or self.key not in self.details:
            return
        key = self.key
        a,b,info = self.metrics[key]
        kind = category(key)
        io = kind in (2,3)
        name,items = self.details[key]
        self.heading.set_text(['CPU',tr('Memory'),self.resource_name(key),tr('Network'),'GPU'][kind])
        self.device.set_text(name)
        self.device.set_tooltip_text(name)
        subtitle=self.devices.get(key,('','',''))[2]
        self.subtitle.set_text(subtitle)
        self.subtitle.set_tooltip_text(subtitle or None)
        self.subtitle.set_visible(bool(subtitle))
        self.cores.set_visible(kind==0 and self.charts.get_active() and self.stack.get_visible_child_name()=='performance')
        captions = [tr('Utilization'),tr('Memory usage'),tr('Disk transfer'),tr('Network traffic'),tr('GPU utilization')]
        if key.endswith(' · RC6'):
            captions[4] = tr('Time outside RC6')
        if io:
            r,w = (tr('Read'),tr('Write')) if kind==2 else (tr('Receive'),tr('Send'))
            items = [('━  '+r,amount(a,True)),('┄  '+w,amount(b,True))]+items
        else:
            items = [(captions[kind],amount(a))]+items
        self.axis.set_text(tr('Logical processor utilization') if not kind and self.cores.get_active() else captions[kind])
        self.scale.set_text(amount(self.limit(key),True) if io else '100%')
        self.duration.set_text(tr('Last 60 samples'))
        for idx,(cell,caption,value) in enumerate(self.cells):
            if cell.get_visible()!=(idx<len(items)):
                cell.set_visible(idx<len(items))
            if idx<len(items):
                title,number = items[idx]
                caption.set_text(title)
                if value.get_text()!=number:
                    value.set_text(number)
                    value.set_tooltip_text(number)
        self.info.set_visible(kind==4)
        self.info.set_text(tr('Time outside RC6 includes periods without graphics processing.') if key.endswith(' · RC6') else info)
        if self.charts.get_active():
            self.graph.queue_draw()

    def draw(self,widget,cr,key=None):
        mini = key is not None
        key = key or self.key
        if key not in self.history:
            return
        w,h = widget.get_allocated_width(),widget.get_allocated_height()
        color = widget.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        rgb = COLORS[category(key)]
        if color.red+color.green+color.blue>1.65:
            rgb=tuple(v+.34*(1-v) for v in rgb)
        if key=='CPU' and not mini and self.cores.get_active() and self.logical:
            cols = math.ceil(math.sqrt(len(self.logical)))
            rows = math.ceil(len(self.logical)/cols)
            cw,ch = w/cols,h/rows
            for n,(index,points) in enumerate(sorted(self.logical.items())):
                cr.save()
                cr.translate(n%cols*cw,n//cols*ch)
                self.series(cr,cw-5,ch-5,points,rgb,100,False)
                if cw>100 and ch>45:
                    cr.set_source_rgba(color.red,color.green,color.blue,.84)
                    cr.set_font_size(12)
                    cr.move_to(9,19)
                    cr.show_text(f'CPU {index}   '+amount(points[-1][0]))
                cr.restore()
        else:
            self.series(cr,w,h,self.history[key],rgb,self.limit(key),mini)

    @staticmethod
    def series(cr,w,h,points,rgb,limit,mini):
        if w<3 or h<3:
            return
        cr.set_line_width(1)
        if not mini:
            cr.set_source_rgba(*rgb,.20)
            for i in range(1,11):
                x = round(i*w/11)+.5
                cr.move_to(x,0)
                cr.line_to(x,h)
            for i in range(1,9):
                y = round(i*h/9)+.5
                cr.move_to(0,y)
                cr.line_to(w,y)
            cr.stroke()
        cr.set_source_rgba(*rgb,.95)
        cr.rectangle(.5,.5,w-1,h-1)
        cr.stroke()
        for j in range(2):
            segments = [[]]
            for i,pair in enumerate(points):
                v = pair[j]
                if v is None:
                    if segments[-1]:
                        segments.append([])
                    continue
                segments[-1].append((1+(60-len(points)+i)*(w-2)/59,h-1.5-min(1,v/limit)*(h-3)))
            for segment in segments:
                if not segment:
                    continue
                cr.move_to(*segment[0])
                for p in segment[1:]:
                    cr.line_to(*p)
                if not j:
                    path = cr.copy_path()
                    cr.line_to(segment[-1][0],h-1)
                    cr.line_to(segment[0][0],h-1)
                    cr.set_source_rgba(*rgb,.18)
                    cr.fill()
                    cr.append_path(path)
                cr.set_source_rgb(*rgb)
                cr.set_line_width(1.2 if mini else 1.7)
                cr.set_dash([5,3] if j else [])
                cr.stroke()
        cr.set_dash([])


if __name__=='__main__':
    GLib.set_prgname('taskmtr')
    GLib.set_application_name('Task Meter')
    window = Window()
    if '--smoke' in sys.argv:
        def fail(*args):
            sys.__excepthook__(*args)
            os._exit(1)
        sys.excepthook = fail
        GLib.timeout_add_seconds(12, lambda: os._exit(2))
    Gtk.main()
