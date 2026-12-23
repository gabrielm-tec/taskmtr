#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
case "${1:-build}" in
  template)
    xgettext --from-code=UTF-8 --language=Python -k -ktr --no-wrap --package-name=taskmtr -o po/taskmtr.pot integration.py languages.py controls.py preferences.py taskops.py task_ui.py taskmtr.py pages.py desktop.py monitor.py devices.py
    ;;
  build)
    for src in po/*.po; do
        code=$(basename "$src" .po)
        dir="locale/$code/LC_MESSAGES"
        mkdir -p "$dir"
        msgfmt --check --verbose "$src" -o "$dir/taskmtr.mo.tmp"
        mv "$dir/taskmtr.mo.tmp" "$dir/taskmtr.mo"
    done
    ;;
  *) echo 'Usage: sh translations.sh [build|template]' >&2; exit 2;;
esac
