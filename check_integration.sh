#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export HOME="$tmp" XDG_CONFIG_HOME="$tmp/.config" XDG_DATA_HOME="$tmp/.local/share"
export XDG_CACHE_HOME="$tmp/.cache" XDG_RUNTIME_DIR="$tmp" TASKMTR_ISOLATED=yes
export XDG_CURRENT_DESKTOP=XFCE GIO_USE_VFS=local
sh install.sh
export PATH="$HOME/.local/bin:$PATH"
dbus-run-session -- /usr/bin/python3 -B check_integration.py
