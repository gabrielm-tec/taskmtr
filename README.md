![Task Meter](docs/banner.png)

# Task Meter

**taskmtr** is a lightweight Linux task manager built with GTK 3. XFCE on X11 is the reference desktop. This is an independent project, unaffiliated with XFCE or Microsoft.

[Português brasileiro](README.pt-BR.md) · [Changes](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Translations](TRANSLATING.md)

## Why I built Task Meter

I missed having a task manager that combined detailed system monitoring and process controls while staying light enough for an older laptop. I wanted to be able to spot a busy process, check a graph and adjust its priority in the same window. If you're moving to Linux from Windows, the layout and optional Ctrl+Shift+Esc shortcut should feel familiar.

## Take a tour

In **Processes**, click CPU or Memory to sort the list. Expand a group to find the process using the most resources.

![Grouped processes with CPU and memory usage in the light theme](docs/processes-en_US.png)

<details>
<summary>Performance · compare CPU, memory, disk and network activity</summary>

Select a resource to inspect its last 60 samples. Optional sidebar graphs are off by default to save CPU time.

![CPU history and sidebar graphs in the dark theme](docs/performance-en_US.png)

</details>

<details>
<summary>Services · find a systemd unit</summary>

Search for `network` to find networking services. Check the state and scope before starting, stopping or restarting a unit. The system may request authorization through Polkit.

![User and system services filtered by the word network](docs/services-en_US.png)

</details>

*Captured in Task Meter 0.1.1 on Kubuntu with KDE Plasma and Wayland.*

## Desktop support and roadmap

I designed Task Meter for **XFCE**. XFCE on X11 remains the reference for usability and resource use. The goal is to run on any Linux distribution, regardless of desktop environment.

- **Tested** — Mint 27 XFCE (X11), Kubuntu 26.10 Plasma and Fedora 45 GNOME (Wayland). XFCE remains the reference desktop.
- **Wayland** — With a StatusNotifier host and hiding enabled, use the title bar minimize button or tray icon. Desktop shortcuts may minimize normally. GNOME needs a compatible extension to display an indicator. If the panel disappears, Task Meter restores its hidden window.
- **Next** — Test fractional scaling, themes and more Wayland compositors.
- **Ongoing** — Compare CPU and memory use against XFCE and document distribution-specific setup and limitations.

![Task Meter desktop integration settings in Brazilian Portuguese](docs/settings.png)

## What it does

- Inspect processes and live CPU, memory, storage, network and GPU activity where supported.
- Adjust priorities, CPU affinity and scheduling, start tasks and manage systemd services.
- View startup applications and user sessions. Choose the refresh interval, graph detail, theme and language.
- Keep a small graph in compatible panels. X11 uses XEmbed. Wayland StatusNotifierItem support is experimental.

## Install Task Meter on Debian-based Linux (amd64)

From the directory containing the downloaded release package, run

```sh
sudo apt install ./taskmtr_0.1.1_amd64.deb
taskmtr
```

Start Task Meter as a regular user. The package includes a separate Polkit helper for supported process actions. System service authorization is handled by systemd.

## Fedora 45 (x86_64)

Run `sudo dnf install ./taskmtr-0.1.1-1.fc45.x86_64.rpm` from the download directory. Launch `taskmtr` as a regular user. Use `sudo dnf remove taskmtr` to uninstall.

Development packages are available under Actions → Linux checks → Artifacts. Use Releases for stable builds.

## Desktop integration

Under Settings → Desktop integration, choose Ctrl+Shift+Esc or record a custom shortcut. XFCE asks before an existing application shortcut is replaced. Task Meter saves the original command for restoration. The separate default option redirects the XFCE launcher ID for your account. It does not replace the xfce4-taskmanager executable. On other desktops use the shortcut settings panel and assign the command `taskmtr`.

Restore both settings before removing the package with `sudo apt remove taskmtr`. If already removed, reinstall to restore them or reset the shortcut from XFCE Keyboard settings and remove only the per-user xfce4-taskmanager.desktop file marked X-TaskMeter-Override=true.

## Run from source

Linux, Python 3.10+, PyGObject, GTK 3 and Cairo are required. Debian-based example:

```sh
sudo apt install python3 python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 iproute2 gettext
sh translations.sh
python3 taskmtr.py
```

Optional native modules accelerate collection and table rendering. Build locally on amd64 with a C compiler, Rust, pkg-config, Python development headers and GTK 3 development headers. No Cargo dependencies are needed.

```sh
sh build-rust.sh
sh build-gtk.sh
sh verificar.sh
sh build-deb.sh
```

The source-only GUI does not install privileged helpers. No NVIDIA driver or tool is bundled. GPU telemetry depends on the available hardware and permissions.

## License and credits

Original code is released under [GPL-3.0-or-later](LICENSE). GTK, GLib, PyGObject, Cairo, Pango, Python, Rust and other dependencies retain their respective licenses. See the [component credits](README.pt-BR.md) and [Rust notices](RUST-NOTICES.txt).
