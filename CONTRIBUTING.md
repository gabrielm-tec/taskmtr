# Contributing

Open an issue describing your distribution, desktop, display protocol, app version and steps to reproduce. Remove usernames, addresses and process arguments from screenshots and logs. For security issues, see [SECURITY.md](SECURITY.md).

Use the system Python with GTK 3 and PyGObject. Run `sh translations.sh` and `sh verificar.sh` on Linux. For the optional native modules run `sh build-rust.sh` and `sh build-gtk.sh` first. Use `sh check_integration.sh` from a graphical session with xfconf and dbus-run-session. It creates a disposable home directory and private session bus.

Keep the Python fallback working and measure CPU and memory when changing collectors or rendering. Document desktop-specific behavior. Submit source changes only, with tests and a description of what you checked. See [TRANSLATING.md](TRANSLATING.md) for translations.

Contributions to the project's original code are licensed under GPL-3.0-or-later.

