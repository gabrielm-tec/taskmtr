# SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys
import threading
from collections import defaultdict
from pathlib import Path
from gi.repository import Gtk, GLib, GObject, Gdk, Gio, Pango
import languages
from languages import tr
from monitor import size
from activity import aggregate

I64 = GObject.TYPE_INT64
NAME,PID,USER,STATE,CPU,RAM,DISK,NET,PPID,NICE,THREADS,PATH,ICON,TOKEN = range(14)
PAGE_NAMES = {
    'tasks':tr('Processes'), 'performance':tr('Performance'), 'startup':tr('Startup apps'),
    'users':tr('Users'), 'details':tr('Details'), 'services':tr('Services'), 'options':tr('Settings')
}
STATES = {'R':tr('Running'),'S':tr('Sleeping'),'D':tr('I/O wait'),'T':tr('Stopped'),
          't':tr('Traced'),'Z':tr('Zombie'),'I':tr('Idle')}
UNIT_STATES = {'running':tr('Running'),'dead':tr('Stopped'),'failed':tr('Failed'),
               'exited':tr('Exited'),'waiting':tr('Waiting'),'start':tr('Starting'),
               'active':tr('Active'),'inactive':tr('Inactive'),'activating':tr('Starting'),
               'deactivating':tr('Stopping')}


def row_box(spacing=8):
    return Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=spacing)


def note(text):
    widget = Gtk.Label(label=text,xalign=0)
    widget.set_margin_start(16)
    widget.set_margin_end(16)
    widget.set_margin_top(8)
    widget.set_margin_bottom(8)
    widget.set_ellipsize(Pango.EllipsizeMode.END)
    widget.set_tooltip_text(text)
    widget.get_style_context().add_class('muted')
    return widget


def applications():
    result = {}
    for app in Gio.AppInfo.get_all():
        exe = app.get_executable()
        icon = app.get_icon()
        if exe and isinstance(icon,Gio.ThemedIcon) and app.should_show():
            name = Path(exe).name
            if name not in ('env','sh','bash','python','python3','flatpak','java','electron','snap'):
                result.setdefault(name,(app.get_display_name(),icon.get_names()[0]))
    return result


def group_key(uid,exe,name):
    base = exe.rpartition('/')[2]
    if base.startswith(('python','node','java','perl','ruby','bash','dash','sh','electron','wine')):
        return (uid,exe,name)
    return (uid,exe or name)


def icon_for(name,exe,uid,apps):
    if name.startswith('python') and exe==sys.executable and uid==os.getuid():
        return name,'text-x-python'
    for key in (Path(exe).name,name):
        if key in apps:
            return apps[key]
    known={'xfce4-panel':'xfce4-panel','xfwm4':'xfwm4','xfdesktop':'user-desktop',
           'xrdp':'preferences-desktop-remote-desktop','Xorg':'video-display',
           'blueman-applet':'bluetooth','pulseaudio':'audio-volume-high','pipewire':'audio-card',
           'nm-applet':'network-wired','xfce4-terminal':'utilities-terminal','Thunar':'system-file-manager',
           'systemd':'preferences-system','dbus-daemon':'network-transmit-receive','sshd':'network-server',
           'xfce4-session':'system-log-out','xfce4-power-man':'battery','lightdm':'system-users'}
    candidate=known.get(name,name)
    if '/' not in candidate and Gtk.IconTheme.get_default().has_icon(candidate):
        return name,candidate
    if '/' not in name and Gtk.IconTheme.get_default().has_icon(name):
        return name,name
    return name,'system-run' if uid==0 else 'application-x-executable'


def task_text():
    try:
        import _taskmtr_gtk
        return GObject.new(GObject.type_from_name('TaskMeterText'))
    except (ImportError,OSError,RuntimeError):
        return Gtk.CellRendererText()


class Pages:
    def setup_pages(self,bar):
        self.tables = {}
        self.commands = {}
        self.snapshots = {}
        self.loading = set()
        self.errors = {}
        self.processes = {}
        self.identities = {}
        self.totals = {}
        self.apps = None
        self.table_specs = {}
        self.actions = {}
        self.ram = 1
        self.finish.set_sensitive(False)
        def action(key,title,func):
            b=Gtk.Button(label=title)
            b.get_style_context().add_class('action')
            b.connect('clicked',func)
            self.actions[key]=b
            bar.add(b)
        action('toggle',tr('Disable'),self.toggle_startup)
        action('open',tr('Go to details'),self.go_details)
        action('start',tr('Start'),lambda *_:self.service_action('start'))
        action('stop',tr('Stop'),lambda *_:self.service_action('stop'))
        action('restart',tr('Restart'),lambda *_:self.service_action('restart'))
        action('reload',tr('Refresh'),lambda *_:self.load_page(self.page()))
        self.query.connect('search-changed',self.search)
        self.query.connect('activate',self.search)
        self.make_table('tasks',[(NAME,tr('Name')),(PID,'PID'),(STATE,tr('Status')),(CPU,'CPU'),
                     (RAM,tr('Memory')),(DISK,tr('Disk')),(NET,tr('Network'))],
                     tr('Disk reads + writes  •  Network shows visible TCP connections only  •  — means unavailable'))
        self.make_table('details',[(NAME,tr('Name')),(PID,'PID'),(USER,tr('User')),(STATE,tr('Status')),
                     (CPU,'CPU'),(RAM,tr('Memory')),(PPID,'PPID'),(NICE,'Nice'),(THREADS,tr('Threads')),
                     (DISK,tr('Disk')),(NET,tr('Network')),(PATH,tr('Executable'))],
                     tr('One row per PID. Scroll horizontally for I/O and executable paths.'))
        self.make_table('users',[(NAME,tr('User')),(PID,'UID'),(STATE,tr('Sessions')),(THREADS,tr('Processes')),
                     (CPU,'CPU'),(RAM,tr('Memory')),(DISK,tr('Disk')),(NET,tr('Network'))],
                     tr('Process owners, including service accounts. Session numbers come from logind.'))
        self.make_table('startup',[(NAME,tr('Name')),(STATE,tr('Status')),(USER,tr('Scope')),(PATH,tr('Desktop file'))],
                     tr('Startup entries for this desktop. Changes apply to your account at the next sign-in.'))
        self.make_table('services',[(NAME,tr('Name')),(STATE,tr('Status')),(USER,tr('Scope')),
                     (PATH,tr('Description'))],tr('User and system services. A shield marks actions that may require authorization.'))

        GLib.timeout_add_seconds(6,self.refresh_external)

    def page(self):
        return self.stack.get_visible_child_name()

    def language_options(self,options):
        row = row_box(14)
        row.set_valign(Gtk.Align.CENTER)
        choice = Gtk.ComboBoxText()
        choice.append('auto',tr('System default'))
        for code in languages.AVAILABLE:
            choice.append(code,languages.language_name(code))
        choice.set_active_id(languages.preference)
        row.pack_start(choice,False,False,0)
        apply = Gtk.Button(label=tr('Apply and restart'))
        apply.set_sensitive(False)
        choice.connect('changed',lambda c:apply.set_sensitive(c.get_active_id()!=languages.preference))
        def restart(_):
            try:
                languages.save(choice.get_active_id())
                os.execv(sys.executable,sys.orig_argv)
            except OSError as exc:
                self.dialog(tr('Unable to apply language'),str(exc))
        apply.connect('clicked',restart)
        row.pack_end(apply,False,False,0)
        options.pack_end(row,False,False,0)
        choice.set_tooltip_text(tr('Current language: {language}').format(language=languages.language_name(languages.current)))
        self.language_choice = choice
        self.apply_language = apply

    def make_table(self,page,columns,hint):
        panel=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.stack.add_titled(panel,page,PAGE_NAMES[page])
        self.table_specs[page]=(panel,columns,hint)

    def ensure_table(self,page):
        if page not in self.table_specs or page in self.tables:
            return
        panel,columns,hint=self.table_specs[page]
        if page in ('tasks','details') and self.apps is None:
            self.apps=applications()
        store=Gtk.TreeStore(str,int,str,str,float,I64,float,float,int,int,int,str,str,str,
                            *([str]*5),*([Gdk.RGBA]*4))
        view=Gtk.TreeView(model=store)
        view.set_enable_search(False)
        view.set_fixed_height_mode(True)
        view.set_search_column(NAME)
        view.set_headers_clickable(True)
        view.get_selection().connect('changed',lambda *_: self.sync_actions() if not self.rendering else None)
        self.rendering=False
        self.tables[page]=view
        self.commands[page]={}
        for idx,title in columns:
            col=Gtk.TreeViewColumn(title)
            col.caption=title
            if idx==STATE:
                col.set_min_width(112)
            if idx==NAME:
                image=Gtk.CellRendererPixbuf(xpad=4)
                image.set_property('stock-size',Gtk.IconSize.MENU)
                col.pack_start(image,False)
                col.add_attribute(image,'icon-name',ICON)
            r=task_text() if page=='tasks' and idx!=NAME else Gtk.CellRendererText()
            col.pack_start(r,True)
            if idx in (CPU,RAM,DISK,NET):
                col.set_alignment(1.)
                col.set_min_width(100 if idx==CPU else 114)
                r.set_property('xalign',1.)
                col.add_attribute(r,'text',15+idx-CPU)
                col.add_attribute(r,'cell-background-rgba',19+idx-CPU)
                if idx in (CPU,RAM):
                    self.totals[page,idx]=col
            elif idx==PID:
                col.add_attribute(r,'text',14)
            else:
                col.add_attribute(r,'text',idx)
                if idx in (NAME,PATH,USER):
                    r.set_property('ellipsize',Pango.EllipsizeMode.END)
                    col.set_min_width({NAME:190,USER:115,PATH:280}[idx])
                    col.set_expand(idx in (NAME,PATH))
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width({NAME:215,USER:120,STATE:120,PATH:300,CPU:100,RAM:114,
                                 DISK:114,NET:114,PID:80,THREADS:105}.get(idx,84))
            col.set_resizable(True)
            col.set_sort_column_id(idx)
            view.append_column(col)
        if page in ('services','startup','details'):
            view.set_has_tooltip(True)
            view.connect('query-tooltip',self.tooltip)
        store.set_sort_column_id(CPU if page in ('tasks','users') else NAME,
                                 Gtk.SortType.DESCENDING if page in ('tasks','users') else Gtk.SortType.ASCENDING)
        scroll=Gtk.ScrolledWindow()
        scroll.add(view)
        panel.pack_start(scroll,True,True,0)
        view.hint=note(hint)
        view.normal_hint=hint
        panel.pack_start(view.hint,False,False,0)
        view.index={}
        view.previous={}
        if page=='tasks':
            self.table=view
            view.connect('row-activated',self.activate_task)
        if page=='users':
            view.connect('row-activated',lambda *_:self.go_details())
        for column in view.get_columns():
            column.get_button().connect('button-press-event',self.header_click,page)
        self.display_columns(page)
        view.connect('button-press-event',self.table_click)
        view.connect('popup-menu',lambda v:self.show_popup(self.table_menu(v),v,None))
        panel.show_all()

    def tooltip(self,view,x,y,keyboard,tooltip):
        if keyboard:
            return False
        pos=view.get_path_at_pos(*view.convert_widget_to_bin_window_coords(x,y))
        if pos:
            row=view.get_model()[pos[0]]
            tooltip.set_text(row[NAME]+'\n'+row[PATH])
            return True
        return False

    def display_fields(self,row,changed):
        # Keep numeric sort keys. Bind presentation values directly in GTK.
        if PID in changed:
            yield 14,str(row[PID]) if row[PID]>=0 else ''
        for idx,base in enumerate((100,self.ram,50*2**20,10*2**20),CPU):
            if idx in changed:
                value=row[idx]
                yield 15+idx-CPU,self.metric_text(idx,value)
                alpha=(.07+.52*min(1,max(0,value)/base*4)) if self.prefs['heat'] else 0
                yield 19+idx-CPU,Gdk.RGBA(red=.14,green=.57,blue=.91,alpha=alpha)

    @staticmethod
    def metric_text(idx,value):
        if value<0:
            return '—'
        if idx==CPU:
            return f'{value:.1f}%'
        return size(value)+('' if idx==RAM else '/s')

    def selection(self):
        page=self.page()
        if page not in self.tables:
            return None
        m,i=self.tables[page].get_selection().get_selected()
        return self.commands[page].get(m.get_value(i,TOKEN)) if i is not None else None

    def sync_actions(self):
        page=self.page()
        item=self.selection()
        single=page in ('tasks','details') and item and item[0]=='pid'
        self.finish.set_visible(page in ('tasks','details'))
        if single:
            from process_ops import blocked
            permitted=not blocked(item[1],item[4])
        else:
            permitted=False
        self.finish.set_sensitive(permitted)
        shield=bool(single and os.geteuid()!=0 and item[3]!=os.geteuid())
        self.mark_admin(self.finish,shield,'process-stop-symbolic')
        self.mark_admin(self.efficiency,shield,'battery-good-symbolic')
        self.efficiency.set_visible(page in ('tasks','details'))
        self.efficiency.set_sensitive(self.finish.get_sensitive())
        batch=single and item[1] in getattr(self.monitor,'batch',())
        caption=tr('Disable efficiency mode') if batch else tr('Efficiency mode')
        if self.efficiency.get_label()!=caption:
            self.efficiency.set_label(caption)
        for key,b in self.actions.items():
            show={'open':page in ('users','tasks'),'toggle':page=='startup',
                  'reload':page in ('startup','services','users')}.get(key,page=='services')
            b.set_visible(show)
            enabled=bool(item)
            if key=='reload':
                enabled=page not in self.loading
            elif show and key=='toggle':
                b.set_label(tr('Enable') if item and item[1] else tr('Disable'))
            elif show and page=='services':
                from desktop import protected_service
                enabled=bool(item and not protected_service(item[0],item[1]) and
                             ((key=='start')!=(item[2]=='active') or key=='restart'))
            if show and page=='services' and key in ('start','stop','restart'):
                self.mark_admin(b,bool(item and item[1]=='system' and os.geteuid()!=0))
            b.set_sensitive(enabled and (page not in self.loading or page in self.snapshots and key=='open'))

    def search(self,entry):
        if self.page() in ('performance','options') and entry.get_text():
            self.navigate('tasks')
        else:
            self.render()

    def activate_task(self,view,path,col):
        if view.get_model()[path][PID]<0:
            if view.row_expanded(path):
                view.collapse_row(path)
            else:
                view.expand_row(path,False)
        else:
            self.go_details()

    def go_details(self,*_):
        item=self.selection()
        if not item:
            return
        self.focus_filter = item
        self.query.set_text('')
        self.navigate('details',keep=True)


    def render(self):
        page=self.page()
        if page not in self.tables:
            return
        view=self.tables[page]
        query=self.query.get_text().casefold().strip()
        if len(self.identities)>max(256,2*len(self.processes)):
            self.identities.clear()
        pending={}
        commands={}
        def include(token,action,name,pid=-1,user='',state='',stats=(-1,-1,-1,-1),
                    ppid=0,nice=0,threads=0,path='',icon='system-run',parent=None):
            pending[token]=(parent,(name,pid,user,state,*stats,ppid,nice,threads,path,icon,token))
            commands[token]=action
        def matches(*parts):
            return not query or any(query in str(v).casefold() for v in parts)
        if page in ('tasks','details','users'):
            groups=defaultdict(list)
            self_pid=os.getpid()
            for pid,rec in self.processes.items():
                name,user,cpu,ram,state,start,uid,disk,net,ppid,nice,threads,exe=rec
                if page=='users':
                    if matches(user,uid):
                        groups[uid].append((pid,rec))
                    continue
                if page=='details' and self.focus_filter:
                    mode,*args=self.focus_filter
                    if mode=='uid' and uid!=args[0]:
                        continue
                    if mode=='pid' and (pid,start)!=(args[0],args[1]):
                        continue
                    if mode=='group' and (group_key(uid,exe,name)!=args[0] or pid==self_pid):
                        continue
                key=(name,exe,uid,pid==self_pid)
                if pid==self_pid:
                    self.identities[key]=('Task Meter','utilities-system-monitor')
                if key not in self.identities:
                    self.identities[key]=icon_for(name,exe,uid,self.apps)
                app,icon=self.identities[key]
                if matches(pid,name,user,exe,app):
                    groups[pid if page=='details' or not self.prefs['grouped'] else ('taskmtr',pid) if pid==self_pid else group_key(uid,exe,name)].append((pid,rec))
            for key,entries in groups.items():
                first=entries[0][1]
                parent=None
                if page=='users':
                    sessions=self.snapshots.get('users',{}).get(key,[])
                    include('u'+str(key),('uid',key),first[1],key,state=', '.join(sessions) or '—',
                            stats=aggregate([r for _,r in entries]),threads=len(entries),icon='avatar-default')
                    continue
                if len(entries)>1:
                    parent='g'+repr(key)
                    app,icon=self.identities[first[0],first[12],first[6],entries[0][0]==self_pid]
                    include(parent,('group',key),f'{app} ({len(entries)})',user=first[1],
                            stats=aggregate([r for _,r in entries]),icon=icon)
                for pid,rec in entries:
                    name,user,cpu,ram,state,start,uid,disk,net,ppid,nice,threads,exe=rec
                    app,icon=self.identities[name,exe,uid,pid==self_pid]
                    token='p'+str((pid,start,parent))
                    include(token,('pid',pid,start,uid,name),app if page=='tasks' and not parent else name,
                            pid,user,tr("Efficiency") if pid in self.monitor.batch else STATES.get(state,state),(cpu,ram,disk,net),ppid,nice,threads,exe,icon,parent)
            if self.metrics:
                for i,k,title in [(CPU,'CPU','CPU'),(RAM,'Memória',tr('Memory'))]:
                    value=self.metrics[k][0]
                    heading=('—' if value is None else f'{value:.0f}%')+'\n'+title
                    if self.totals[page,i].get_title()!=heading:
                        self.totals[page,i].set_title(heading)
        elif page=='startup':
            for name,hidden,path,local,icon,missing in self.snapshots.get(page,[]):
                state=tr('Disabled') if hidden else tr('Unavailable') if missing else tr('Enabled')
                if matches(name,path.name,state):
                    include(path.name,(path,hidden),name,user=tr('User') if local else tr('System'),
                            state=state,path=str(path),icon=icon if icon and '/' not in icon else 'application-x-executable')
        elif page=='services':
            for name,scope,active,sub,desc in self.snapshots.get(page,[]):
                state=UNIT_STATES.get(sub,UNIT_STATES.get(active,sub))
                if matches(name,desc,scope,state):
                    include(scope+name,(name,scope,active),name.removesuffix('.service'),
                            user=tr('User') if scope=='user' else tr('System'),state=state,path=desc)
        self.commands[page]=commands
        store=view.get_model()
        self.rendering=True
        try:
            for token in sorted(view.index.keys()-pending.keys(),key=lambda t:t.startswith('g')):
                store.remove(view.index.pop(token))
            style=(self.prefs['heat'],self.ram)
            restyle=getattr(view,'resource_style',None)!=style
            for token,(parent,row) in pending.items():
                if token not in view.index:
                    values=list(row)+[None]*9
                    for n,v in self.display_fields(row,range(14)):
                        values[n]=v
                    view.index[token]=store.append(view.index.get(parent),values)
                elif restyle or view.previous.get(token)!=pending[token]:
                    old=view.previous[token][1]
                    changes={n:v for n,v in enumerate(row) if old[n]!=v}
                    changes.update(dict(self.display_fields(row,range(14) if restyle else changes)))
                    if changes:
                        store.set(view.index[token],list(changes),list(changes.values()))
            view.resource_style=style
            view.previous=pending
        finally:
            self.rendering=False
        hint=self.errors.get(page) or view.normal_hint
        if page=='details' and self.focus_filter:
            hint=tr('Filtered selection. Click Details again to show all processes.')
        if view.hint.get_text()!=hint:
            view.hint.set_text(hint)
            view.hint.set_tooltip_text(hint)
        self.status.set_text(tr('Loading…') if page in self.loading and not pending else
                             tr('Items: {count}').format(count=store.iter_n_children(None)))
        self.sync_actions()

    def refresh_external(self):
        if self.visible_page() in ('users','services') and not self.pause.get_active():
            self.load_page(self.page())
        return True

    def load_page(self,page,change=None):
        import desktop
        if page in self.loading:
            if change:
                def retry():
                    if page in self.loading:
                        return True
                    self.load_page(page,change)
                    return False
                GLib.timeout_add(150,retry)
            return
        self.loading.add(page)
        if page not in self.snapshots or change:
            self.sync_actions()
        def worker():
            try:
                if change:
                    change()
                data={'users':desktop.sessions,'services':desktop.services,'startup':desktop.startup}[page]()
                values,errors=data if page=='services' else (data,[])
                GLib.idle_add(finish,values,' '.join(errors))
            except Exception as exc:
                GLib.idle_add(finish,None,str(exc))
        def finish(values,error):
            self.loading.discard(page)
            self.errors[page]=error
            if values is not None:
                self.snapshots[page]=values
            if self.page()==page:
                self.render()
            if change and error:
                if page=='services' and ('timed out' in error.lower() or 'timeout' in error.lower()):
                    self.dialog(tr('Operation timed out'),tr('Check the service status before trying again. The authorization request may have expired.'))
                else:
                    self.dialog(tr('Operation failed'),error)
        threading.Thread(target=worker,daemon=True).start()

    def toggle_startup(self,*_):
        import desktop
        item=self.selection()
        if item:
            path,hidden=item
            action=tr('Enable') if hidden else tr('Disable')
            if self.dialog(action+' · '+path.name,tr('Change startup for your account at the next sign-in?'),action):
                self.load_page('startup',lambda:desktop.set_hidden(path,not hidden))

    def service_action(self,verb):
        import desktop
        item=self.selection()
        if item and item[1] in ('user','system'):
            name,scope=item[:2]
            if desktop.protected_service(name,scope):
                return
            title=self.actions[verb].get_label()
            message=tr('This can interrupt applications in your session.')
            if scope=='system':
                message=tr('This affects all users. System services may require authorization.')
            if self.dialog(title+' · '+name,message,title):
                self.load_page('services',lambda:desktop.change_service(name,verb,scope))

