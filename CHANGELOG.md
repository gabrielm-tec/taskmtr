# Changelog

## 0.1.1

- Hide and restore from the Wayland indicator and GTK title bar when a tray host is available.
- Build native DEB and Fedora RPM packages in GitHub Actions.
- Add English and Brazilian Portuguese screenshot tours of Processes, Performance and Services.

## 0.1.0

First release. The command and Debian package are both named `taskmtr`.

- Monitor processes, CPU, RAM, storage, network interfaces and supported GPUs.
- Manage startup items, users, process details and systemd services.
- Request authorization for supported operations through Polkit.
- Choose a theme, language, update rate and graph visibility.
- Opt into a per-user XFCE launcher override and a reversible global shortcut.
- Support an experimental Wayland tray via StatusNotifierItem.

The reference desktop is XFCE on X11. Plasma and GNOME still need end-to-end validation. Restore launcher and shortcut changes before uninstalling. No proprietary drivers or NVIDIA utilities are included.

