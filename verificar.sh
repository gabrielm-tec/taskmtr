#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
if [ -r /etc/os-release ]; then
    grep '^PRETTY_NAME=' /etc/os-release
fi
uname -rm
/usr/bin/python3 --version
/usr/bin/python3 -B -m unittest -v test_monitor test_features test_tcp test_native test_devices test_policy
/usr/bin/python3 -B - <<'PY'
from monitor import Monitor, size, native_collector
print('Coletor disponível', 'Rust' if native_collector() else 'Python')
import time
m = Monitor()
m.sample()
time.sleep(1)
metrics, processes = m.sample()
if not processes:
    raise SystemExit('Nenhum processo visível.')
print(len(processes), 'processos')
for key, (a,b,_) in metrics.items():
    if key.startswith(('Disco','Rede')):
        print(key, *(size(v)+'/s' if v is not None else '—' for v in (a,b)))
    else:
        print(key, 'indisponível' if a is None else f'{a:.1f}%')
import gi
gi.require_version('Gtk','3.0')
gi.require_foreign('cairo')
from gi.repository import Gtk
print('GTK', Gtk.get_major_version(), Gtk.get_minor_version())
PY
if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    /usr/bin/python3 -B taskmtr.py --smoke
elif command -v xvfb-run >/dev/null && command -v xauth >/dev/null; then
    xvfb-run -a /usr/bin/python3 -B taskmtr.py --smoke
else
    echo 'Teste gráfico pendente. Execute sh verificar.sh no terminal da sessão XFCE.'
    exit 0
fi
echo 'Teste gráfico concluído.'
