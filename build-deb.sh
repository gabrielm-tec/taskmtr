#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
umask 022
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"
app="$root/usr/lib/taskmtr"
mkdir -p "$app" "$root/DEBIAN" "$root/usr/bin"
install -m644 integration.py indicator.py monitor.py devices.py taskmtr.py pages.py desktop.py languages.py controls.py preferences.py taskops.py process_ops.py task_ui.py activity.py tcp_linux.py native.py "$app/"
icons="$root/usr/share/icons/hicolor"
install -Dm644 icons/taskmtr.svg "$icons/scalable/apps/taskmtr.svg"
install -Dm644 icons/taskmtr-symbolic.svg "$icons/symbolic/apps/taskmtr-symbolic.svg"
install -Dm644 icons/taskmtr.svg "$app/icons/taskmtr.svg"
for size in 16 22 24 32 48 64 128 256 512; do
    install -Dm644 "icons/$size/taskmtr.png" "$icons/${size}x${size}/apps/taskmtr.png"
done
install -Dm644 docs/banner.png "$root/usr/share/doc/taskmtr/docs/banner.png"
install -Dm644 docs/settings.png "$root/usr/share/doc/taskmtr/docs/settings.png"
for f in locale/*/LC_MESSAGES/taskmtr.mo; do
    [ -f "$f" ] && install -Dm644 "$f" "$app/$f"
done
arch=all
extra=''
for f in _taskmtr*.abi3.so; do
    [ -f "$f" ] || continue
    arch=$(dpkg --print-architecture)
    [ "$arch" = amd64 ] && LC_ALL=C readelf -h "$f" | grep -q 'X86-64' || { echo 'Expected amd64 modules' >&2; exit 1; }
    install -m644 "$f" "$app/"
    extra=', libc6 (>= 2.33), libgcc-s1'
done
install -Dm644 README.pt-BR.md "$root/usr/share/doc/taskmtr/README.pt-BR.md"
install -Dm644 README.md "$root/usr/share/doc/taskmtr/README.md"
{
    printf '%s\n' 'Task Meter — GPL-3.0-or-later' 'Rust notices: RUST-NOTICES.txt' ''
    cat LICENSE
} > "$root/usr/share/doc/taskmtr/copyright"
install -m644 LICENSE "$root/usr/share/doc/taskmtr/"
install -m644 RUST-NOTICES.txt "$root/usr/share/doc/taskmtr/"
install -Dm755 process_ops.py "$root/usr/libexec/taskmtr-task"
install -Dm644 org.taskmtr.process.policy "$root/usr/share/polkit-1/actions/org.taskmtr.process.policy"
cat > "$root/usr/bin/taskmtr" <<'PY'
#!/usr/bin/python3 -IB
import runpy
import sys
from pathlib import Path
app = Path(__file__).resolve().parents[1] / 'lib' / 'taskmtr'
sys.path.insert(0, str(app))
runpy.run_path(str(app / 'taskmtr.py'), run_name='__main__')
PY
chmod 755 "$root/usr/bin/taskmtr"
mkdir -p "$root/usr/share/applications"
cat > "$root/usr/share/applications/taskmtr.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Task Meter
GenericName=Task Manager
GenericName[pt_BR]=Gerenciador de tarefas
Exec=/usr/bin/taskmtr
Icon=taskmtr
Categories=System;Monitor;
Terminal=false
EOF
version=0.1.0~beta1
cat > "$root/DEBIAN/control" <<EOF
Package: taskmtr
Version: $version
Architecture: $arch
Maintainer: gabrielm-tec <87446544+gabrielm-tec@users.noreply.github.com>
Section: utils
Priority: optional
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-3.0, pkexec | policykit-1, polkitd | policykit-1$extra
Recommends: iproute2
Description: GTK task manager with per-operation Polkit authorization
EOF
dpkg-deb --root-owner-group --build "$root" "taskmtr_${version}_${arch}.deb"
