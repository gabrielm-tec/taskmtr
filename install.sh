#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
dest="$HOME/.local/share/taskmtr"
apps="$HOME/.local/share/applications"
mkdir -p "$dest" "$apps" "$HOME/.local/bin"
launcher="$HOME/.local/bin/taskmtr"
if [ -e "$launcher" ] && ! grep -q '^# Task Meter user launcher$' "$launcher"; then
    echo "Existing launcher: $launcher" >&2
    exit 1
fi
tmp=$(mktemp "$HOME/.local/bin/.taskmtr.XXXXXXXX")
cat > "$tmp" <<'EOF'
#!/bin/sh
# Task Meter user launcher
exec /usr/bin/python3 "$HOME/.local/share/taskmtr/taskmtr.py" "$@"
EOF
chmod 755 "$tmp"
mv -f "$tmp" "$launcher"
install -m 644 integration.py indicator.py monitor.py devices.py taskmtr.py pages.py desktop.py languages.py controls.py preferences.py taskops.py process_ops.py task_ui.py activity.py tcp_linux.py native.py LICENSE README.md README.pt-BR.md TRANSLATING.md "$dest/"
# Replace the mapped object atomically if a previous instance is running.
if [ -f _taskmtr.abi3.so ]; then
    install -m 644 RUST-NOTICES.txt "$dest/"
    tmp=$(mktemp "$dest/.taskmtr.XXXXXXXX")
    install -m 644 _taskmtr.abi3.so "$tmp"
    mv -f "$tmp" "$dest/_taskmtr.abi3.so"
else
    rm -f "$dest/_taskmtr.abi3.so"
fi
if [ -f _taskmtr_gtk.abi3.so ]; then
    tmp=$(mktemp "$dest/.taskmtr-gtk.XXXXXXXX")
    install -m 644 _taskmtr_gtk.abi3.so "$tmp"
    mv -f "$tmp" "$dest/_taskmtr_gtk.abi3.so"
else
    rm -f "$dest/_taskmtr_gtk.abi3.so"
fi
icons="$HOME/.local/share/icons/hicolor"
install -Dm644 icons/taskmtr.svg "$icons/scalable/apps/taskmtr.svg"
install -Dm644 icons/taskmtr-symbolic.svg "$icons/symbolic/apps/taskmtr-symbolic.svg"
install -Dm644 icons/taskmtr.svg "$dest/icons/taskmtr.svg"
for size in 16 22 24 32 48 64 128 256 512; do
    install -Dm644 "icons/$size/taskmtr.png" "$icons/${size}x${size}/apps/taskmtr.png"
done
install -Dm644 docs/banner.png "$dest/docs/banner.png"
install -Dm644 docs/settings.png "$dest/docs/settings.png"
for catalog in locale/*/LC_MESSAGES/taskmtr.mo; do
    [ -f "$catalog" ] || continue
    install -D -m 644 "$catalog" "$dest/$catalog"
done
cat > "$apps/taskmtr.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Task Meter
GenericName=Task Manager
GenericName[pt_BR]=Gerenciador de tarefas
Exec=/usr/bin/python3 "$dest/taskmtr.py"
Icon=taskmtr
Categories=System;Monitor;
Terminal=false
EOF
echo 'Task Meter instalado no menu Sistema.'
