# SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys
import threading
from gi.repository import Gtk, GLib, Gdk
import cairo
from languages import tr
from controls import Popup, row, text, style, symbol


def info(area,message):
    line=style(text(message),'muted')
    line.set_line_wrap(True)
    line.set_max_width_chars(56)
    area.add(line)


def form(window,title,submit):
    d=Gtk.Dialog(title=title,transient_for=window,modal=True,destroy_with_parent=True)
    d.add_button(tr('Cancel'),Gtk.ResponseType.CANCEL)
    ok=d.add_button(submit,Gtk.ResponseType.OK)
    ok.get_style_context().add_class('suggested-action')
    area=d.get_content_area()
    area.set_border_width(19)
    area.set_spacing(13)
    area.set_size_request(410,-1)
    return d,area,ok


class TaskTools:
    def new_task(self,*_):
        import shlex, taskops
        d,area,ok=form(self,tr('Run new task'),tr('Run'))
        entry=Gtk.Entry()
        entry.set_placeholder_text('xterm')
        entry.set_activates_default(True)
        d.set_default_response(Gtk.ResponseType.OK)
        ok.set_sensitive(False)
        entry.connect('changed',lambda e:ok.set_sensitive(bool(e.get_text().strip())))
        area.add(style(text(tr('Program and arguments')),'page'))
        line=row()
        line.pack_start(entry,True,True,0)
        browse=Gtk.Button(label=tr('Browse…'))
        def choose(*_):
            picker=Gtk.FileChooserDialog(title=tr('Choose a program'),transient_for=d,
                                         action=Gtk.FileChooserAction.OPEN)
            picker.add_button(tr('Cancel'),Gtk.ResponseType.CANCEL)
            picker.add_button(tr('Open'),Gtk.ResponseType.OK)
            picker.set_current_folder('/usr/bin')
            if picker.run()==Gtk.ResponseType.OK:
                entry.set_text(shlex.quote(picker.get_filename()))
            picker.destroy()
        browse.connect('clicked',choose)
        line.add(browse)
        area.add(line)
        info(area,tr('Programs launched here will run as root.') if os.geteuid()==0 else
             tr('Runs as your user, without a shell. Quote paths containing spaces.'))
        d.show_all()
        entry.grab_focus()
        while d.run()==Gtk.ResponseType.OK:
            try:
                taskops.launch(entry.get_text())
                break
            except (OSError,ValueError) as exc:
                self.dialog(tr('Could not start task'),str(exc))
        d.destroy()

    def configure_task(self,operation):
        import taskops
        item=self.selection()
        if not item or item[0]!='pid':
            return
        try:
            current=taskops.inspect(item,operation)
        except (OSError,ValueError,IndexError) as exc:
            self.dialog(tr('Action unavailable'),taskops.explain(exc))
            return
        title={'batch':tr('Efficiency mode'),'nice':tr('Set priority'),
               'affinity':tr('Set affinity')}[operation]
        d,area,ok=form(self,title,tr('Apply'))
        area.add(style(text(f'{item[4]}   ·   PID {item[1]}'),'page'))
        if operation=='batch':
            enable=current!=os.SCHED_BATCH
            ok.set_label(tr('Enable') if enable else tr('Disable'))
            if enable:
                info(area,tr('Use SCHED_BATCH to favor interactive tasks. This may reduce responsiveness. It does not cap CPU usage.'))
            else:
                info(area,tr('Restore normal Linux scheduling (SCHED_OTHER).'))
            get_value=lambda:enable
        elif operation=='nice':
            line=row()
            line.pack_start(text(tr('Priority (nice)')),True,True,0)
            spin=Gtk.SpinButton.new_with_range(-20,19,1)
            spin.set_value(current)
            spin.set_numeric(True)
            line.add(spin)
            area.add(line)
            info(area,tr('Lower numbers mean higher priority. Increasing priority, even to undo a change, may require additional permissions.'))
            get_value=spin.get_value_as_int
        else:
            area.add(text(tr('Allowed logical processors')))
            switches={}
            grid=Gtk.Grid(column_spacing=18,row_spacing=8)
            for n,cpu in enumerate(taskops.cpus()):
                check=Gtk.CheckButton(label=f'CPU {cpu}')
                check.set_active(cpu in current)
                switches[cpu]=check
                grid.attach(check,n%4,n//4,1,1)
            scroller=Gtk.ScrolledWindow()
            scroller.set_size_request(390,min(250,42*((len(switches)+3)//4)+6))
            scroller.add(grid)
            area.add(scroller)
            get_value=lambda:{cpu for cpu,b in switches.items() if b.get_active()}
            def validate(*_):
                ok.set_sensitive(bool(get_value()))
            for b in switches.values():
                b.connect('toggled',validate)
            all_cpus=Gtk.Button(label=tr('Select all'))
            all_cpus.set_halign(Gtk.Align.START)
            all_cpus.connect('clicked',lambda *_:[b.set_active(True) for b in switches.values()])
            area.add(all_cpus)
            validate()
        info(area,tr('Applies to all current threads of this process.'))
        d.show_all()
        if d.run()==Gtk.ResponseType.OK:
            value=get_value()
            self.perform(item,operation,[taskops.identity(item)],value,title)
        d.destroy()

    def mark_admin(self,button,needed,ordinary=None):
        if getattr(button,'admin_hint',False)==needed:
            return
        button.admin_hint=needed
        image='security-high-symbolic' if needed else ordinary
        button.set_image(symbol(image,16) if image else None)
        button.set_always_show_image(bool(image))
        button.set_tooltip_text(tr('May require administrator authorization.') if needed else None)

    def perform(self,item,op,targets,value,title,authorized=False):
        import taskops
        def run():
            try:
                if authorized:
                    taskops.elevate(op,targets,value)
                else:
                    taskops.process_ops.execute(op,targets,value)
            except PermissionError as exc:
                if not authorized and os.geteuid()!=0:
                    GLib.idle_add(self.request_admin,item,op,targets,value,title)
                else:
                    GLib.idle_add(self.task_error,taskops.explain(exc))
            except (OSError,RuntimeError,ValueError,IndexError,AttributeError) as exc:
                GLib.idle_add(self.task_error,taskops.explain(exc))
            GLib.idle_add(self.after_update)
        threading.Thread(target=run,daemon=True).start()

    def request_admin(self,item,op,targets,value,title):
        prompt=tr('Permission denied. Retry this operation with administrator authorization?')
        if op=='tree':
            prompt+=' '+tr('Processes: {count}').format(count=len(targets))
        if self.dialog(title+' · '+item[4]+' (PID '+str(item[1])+')',prompt,tr('Authorize')):
            self.perform(item,op,targets,value,title,True)
        return False

    def after_update(self):
        self.tick()
        return False

    def task_error(self,error):
        self.dialog(tr('Operation failed'),error)
        return False

    def tray_setup(self):
        self.tray=None
        self.hidden_by_tray=False
        self.restoring=False
        if '--smoke' in sys.argv:
            return
        if 'X11' in type(self.get_display()).__name__:
            self.tray=Gtk.StatusIcon.new_from_icon_name('taskmtr')
            self.tray.set_title('Task Meter')
            self.tray.set_tooltip_text('Task Meter')
            self.tray.connect('activate',self.tray_toggle)
            self.tray.connect('popup-menu',self.tray_menu)
            self.tray.connect('notify::embedded',self.tray_state)
        elif os.geteuid() == 0:
            for key in ('tray','hide_tray'):
                self.controls[key].set_sensitive(False)
            return
        else:
            from indicator import Indicator
            self.tray=Indicator(self)
            # GTK 3 does not reliably report compositor minimization on Wayland.
            button=Gtk.Button.new_from_icon_name('window-minimize-symbolic',Gtk.IconSize.BUTTON)
            button.set_no_show_all(True)
            button.set_relief(Gtk.ReliefStyle.NONE)
            button.set_tooltip_text(tr('Hide from taskbar when minimized'))
            button.get_accessible().set_name(button.get_tooltip_text())
            button.connect('clicked',self.tray_toggle)
            self.get_titlebar().pack_end(button)
            self.tray_minimize=button
        self.connect('window-state-event',self.minimize_tray)
        def shutdown(*_):
            self.hidden_by_tray=False
            self.tray.set_visible(False)
        self.connect('destroy',shutdown)
        self.tray_refresh()

    def tray_state(self,*_):
        embedded=self.tray.is_embedded() and self.prefs['tray']
        if not isinstance(self.tray,Gtk.StatusIcon):
            custom=embedded and self.prefs['hide_tray']
            if custom != self.tray_minimize.get_visible():
                self.get_titlebar().set_decoration_layout(
                    ':maximize,close' if custom else ':minimize,maximize,close')
                self.tray_minimize.set_visible(custom)
            self.controls['tray'].set_tooltip_text(None if embedded else tr('Only available when the tray icon is connected.'))
        self.controls['hide_tray'].set_sensitive(embedded)
        if not embedded and self.hidden_by_tray:
            self.tray_show()

    def tray_refresh(self):
        if not getattr(self,'tray',None):
            return
        self.tray.set_visible(self.prefs['tray'])
        self.tray_state()
        self.paint_tray()

    def minimize_tray(self,window,event):
        if self.restoring or not event.changed_mask & Gdk.WindowState.ICONIFIED:
            return False
        if (event.new_window_state & Gdk.WindowState.ICONIFIED and self.prefs['tray']
                and self.prefs['hide_tray'] and self.tray.is_embedded()):
            self.hidden_by_tray=True
            self.hide()
        return False

    def tray_show(self,*_):
        self.hidden_by_tray=False
        self.restoring=True
        self.deiconify()
        self.show()
        self.present()
        def restored():
            self.deiconify()
            self.restoring=False
            return False
        GLib.timeout_add(160,restored)

    def tray_toggle(self,*_):
        # Wayland compositors may never report ICONIFIED to GTK 3.
        if not isinstance(self.tray,Gtk.StatusIcon):
            if (self.get_visible() and self.prefs['tray'] and self.prefs['hide_tray']
                    and self.tray and self.tray.is_embedded()):
                self.hidden_by_tray=True
                self.hide()
            else:
                self.tray_show()
            return
        if self.get_visible() and self.get_window() and not self.get_window().get_state() & Gdk.WindowState.ICONIFIED:
            self.iconify()
        else:
            self.tray_show()

    def tray_menu(self,icon,button,time):
        menu=Popup()
        menu.add_action(tr('Show Task Meter'),self.tray_show)
        menu.add_action(tr('Run new task'),self.new_task)
        menu.add_action(self.pause.get_label(),lambda:self.pause.set_active(not self.pause.get_active()))
        menu.separator()
        menu.add_action(tr('Quit'),self.destroy)
        self.active_popup=menu
        menu.show_all()
        if isinstance(icon,Gtk.StatusIcon):
            menu.popup(None,None,Gtk.StatusIcon.position_menu,icon,button,time)
        else:
            menu.popup_at_widget(self.menu,Gdk.Gravity.SOUTH_WEST,Gdk.Gravity.NORTH_WEST,None)

    def paint_tray(self):
        if not getattr(self,'tray',None) or not self.prefs['tray'] or not self.tray.is_embedded() or not self.history.get('CPU'):
            return
        pixels=max(16,min(64,self.tray.get_size()))
        surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,pixels,pixels)
        cr=cairo.Context(surface)
        cr.set_source_rgba(.035,.09,.14,.96)
        cr.paint()
        cpu=list(self.history['CPU'])[-pixels:]
        cr.set_line_width(1.2)
        for x,(value,_) in enumerate(cpu,pixels-len(cpu)):
            if value is not None:
                cr.set_source_rgb(.16,.80,.98)
                cr.move_to(x+.5,pixels)
                cr.line_to(x+.5,pixels-max(1,value*pixels/100))
                cr.stroke()
        memory=self.metrics['Memória'][0]
        cr.set_source_rgb(1,.70,.24)
        y=max(1,min(pixels-1,pixels*(1-memory/100)))
        cr.set_line_width(1.7)
        cr.move_to(0,y)
        cr.line_to(pixels,y)
        cr.stroke()
        self.tray.set_from_pixbuf(Gdk.pixbuf_get_from_surface(surface,0,0,pixels,pixels))
        load=cpu[-1][0]
        usage='—' if load is None else f'{load:.1f}%'
        tip='Task Meter'+('  ·  '+tr('Paused') if self.pause.get_active() else '')
        self.tray.set_tooltip_text(f"{tip}\nCPU   {usage}\n{tr('Memory')}   {memory:.1f}%")

