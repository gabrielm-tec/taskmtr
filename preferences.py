# SPDX-License-Identifier: GPL-3.0-or-later
"""Per-user display preferences, independent of the desktop settings."""
import json
import os
from pathlib import Path
from languages import SETTING

FILE = SETTING.with_name('preferences.json')
SPEEDS = {'high':500, 'normal':1000, 'low':4000}
START_PAGES = ('tasks','performance','startup','users','details','services')
DEFAULT = dict(theme='system', start='tasks', speed='normal', top=False, grouped=True,
               heat=True, charts=True, minis=False, tray=True, hide_tray=False, logical=False, expanded=True, minimized=False, hidden={})
CHOICES = {'theme':('system','light','dark'), 'speed':tuple(SPEEDS), 'start':START_PAGES}


def load(path=None):
    values = dict(DEFAULT,hidden={})
    try:
        raw = json.loads((path or FILE).read_text('utf8'))
    except (OSError,ValueError):
        return values
    if isinstance(raw,dict):
        for key,default in DEFAULT.items():
            value=raw.get(key)
            if key=='hidden' and isinstance(value,dict):
                values[key]={page:sorted({n for n in ids if type(n) is int and 1<=n<=11})
                             for page,ids in value.items() if page in START_PAGES and isinstance(ids,list)}
                continue
            if type(value) is type(default) and (key not in CHOICES or value in CHOICES[key]):
                values[key]=value
    if not values["charts"]:
        values["minis"]=False
    return values


def save(values,path=None):
    target=path or FILE
    target.parent.mkdir(parents=True,exist_ok=True)
    import tempfile
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as out:
        name=Path(out.name)
    try:
        name.write_text(json.dumps(values,indent=2)+'\n',encoding='utf8')
        os.replace(name,target)
    finally:
        name.unlink(missing_ok=True)


def variant(system,dark):
    if system.lower().startswith('breeze'):
        candidate = 'Breeze-Dark' if dark else 'Breeze'
        if (Path('/usr/share/themes')/candidate/'gtk-3.0/gtk.css').exists():
            return candidate
    if system.startswith(('Mint-Y','Mint-L')):
        base=system[:6]
        suffix=system[6:].removeprefix('-Darker').removeprefix('-Dark')
        candidate=base+('-Dark' if dark else '')+suffix
        if (Path('/usr/share/themes')/candidate/'gtk-3.0/gtk.css').exists():
            return candidate
    return 'Adwaita-dark' if dark else 'Adwaita'

