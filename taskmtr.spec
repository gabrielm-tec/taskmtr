# SPDX-License-Identifier: GPL-3.0-or-later
%global debug_package %{nil}
Name: taskmtr
Version: 0.1.1
Release: 1%{?dist}
Summary: Lightweight GTK task manager for Linux
License: GPL-3.0-or-later AND (MIT OR Apache-2.0)
URL: https://github.com/gabrielm-tec/taskmtr
Source0: %{name}-%{version}.tar.gz
ExclusiveArch: x86_64
BuildRequires: python3
BuildRequires: tar
BuildRequires: gzip
BuildRequires: gtk3
BuildRequires: rust
BuildRequires: gcc
BuildRequires: python3-devel
BuildRequires: gtk3-devel
BuildRequires: pkgconf-pkg-config
BuildRequires: gettext
Requires: python3 >= 3.10
Requires: python3-gobject
Requires: python3-cairo
Requires: gtk3
Requires: polkit
Requires: glibc >= 2.33
Requires: libgcc
Recommends: iproute

%description
Task Meter monitors processes, CPU, memory, storage, network and available GPUs.
Includes an isolated Polkit helper. System services use systemd authorization.

%prep
%setup -q

%build
sh translations.sh
sh build-rust.sh
sh build-gtk.sh

%install
app=%{buildroot}%{_prefix}/lib/taskmtr
mkdir -p "$app" %{buildroot}%{_bindir}
install -m644 integration.py indicator.py monitor.py devices.py taskmtr.py pages.py desktop.py languages.py controls.py preferences.py taskops.py process_ops.py task_ui.py activity.py tcp_linux.py native.py _taskmtr*.abi3.so "$app/"
for f in locale/*/LC_MESSAGES/taskmtr.mo; do
  install -Dm644 "$f" "$app/$f"
done
install -Dm644 icons/taskmtr.svg "$app/icons/taskmtr.svg"
for size in 16 22 24 32 48 64 128 256 512; do
  install -Dm644 icons/$size/taskmtr.png "%{buildroot}%{_datadir}/icons/hicolor/${size}x${size}/apps/taskmtr.png"
done
install -Dm644 icons/taskmtr.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/taskmtr.svg
install -Dm644 icons/taskmtr-symbolic.svg %{buildroot}%{_datadir}/icons/hicolor/symbolic/apps/taskmtr-symbolic.svg
install -Dm755 process_ops.py %{buildroot}%{_libexecdir}/taskmtr-task
install -Dm644 org.taskmtr.process.policy %{buildroot}%{_datadir}/polkit-1/actions/org.taskmtr.process.policy
# Keep the Debian and RPM launchers identical, including Python isolation flags.
sed -n '/^#!\/usr\/bin\/python3 -IB$/,/^runpy.run_path/p' build-deb.sh > %{buildroot}%{_bindir}/taskmtr
grep -q '^runpy.run_path' %{buildroot}%{_bindir}/taskmtr
chmod 755 %{buildroot}%{_bindir}/taskmtr
mkdir -p %{buildroot}%{_datadir}/applications
sed -n '/^\[Desktop Entry\]$/,/^Terminal=false$/p' build-deb.sh > %{buildroot}%{_datadir}/applications/taskmtr.desktop
grep -q '^Exec=/usr/bin/taskmtr$' %{buildroot}%{_datadir}/applications/taskmtr.desktop
for f in README.md README.pt-BR.md docs/banner.png docs/settings.png; do
  install -Dm644 "$f" "%{buildroot}%{_docdir}/taskmtr/$f"
done
%check
python3 -IB -c 'import sys;sys.path.insert(0,".");import _taskmtr, _taskmtr_gtk'
%files
%license LICENSE RUST-NOTICES.txt
%{_bindir}/taskmtr
%{_prefix}/lib/taskmtr
%{_libexecdir}/taskmtr-task
%{_datadir}/applications/taskmtr.desktop
%{_datadir}/icons/hicolor/*/apps/taskmtr*.png
%{_datadir}/icons/hicolor/*/apps/taskmtr*.svg
%{_datadir}/polkit-1/actions/org.taskmtr.process.policy
%{_docdir}/taskmtr

