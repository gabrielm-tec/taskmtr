#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
include=${PYTHON_INCLUDE:-$(python3 -c 'import sysconfig; print(sysconfig.get_path("include"))')}
out=$(mktemp ./.taskmtr-gtk.XXXXXXXX)
trap 'rm -f "$out"' EXIT
cc -O3 -Wall -shared -fPIC -I"$include" $(pkg-config --cflags gtk+-3.0) paint.c -o "$out" $(pkg-config --libs gtk+-3.0) -s
chmod 644 "$out"
mv -f "$out" _taskmtr_gtk.abi3.so
