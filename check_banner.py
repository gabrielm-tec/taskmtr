# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the warning without acquiring privileges. Run with python3 check_banner.py light or dark."""
import os
import sys
from unittest.mock import patch
import tempfile
from pathlib import Path

if __name__ == '__main__':
    assert os.geteuid() != 0
    config = tempfile.TemporaryDirectory()
    os.environ['XDG_CONFIG_HOME'] = config.name
    folder = Path(config.name)/'taskmtr'
    folder.mkdir()
    (folder/'language').write_text('pt_BR')
    import preferences
    from taskmtr import Window, Gtk, GLib, Gdk
    theme = sys.argv[1]
    preferences.load = lambda: dict(preferences.DEFAULT,theme=theme,tray=False)
    Window.settings = lambda *_:False
    admin = theme != 'system'
    with patch.object(os,'geteuid',return_value=0 if admin else os.getuid()):
        w = Window()
    def steps():
        for page in (*preferences.START_PAGES,'options','about'):
            w.navigate(page)
            yield 800
            b = w.admin_banner
            if admin:
                assert b.get_mapped() and b.get_allocated_height() >= 70
                if page == 'about' and len(sys.argv)>2:
                    g = w.get_window()
                    Gdk.pixbuf_get_from_window(g,0,0,g.get_width(),g.get_height()).savev(sys.argv[2],'png',[],[])
            else:
                assert b is None
        print('PASS',theme,flush=True)
        Gtk.main_quit()
    it = steps()
    def advance():
        delay = next(it,None)
        if delay:
            GLib.timeout_add(delay,advance)
    GLib.idle_add(advance)
    GLib.timeout_add_seconds(22,lambda:os._exit(2))
    Gtk.main()
