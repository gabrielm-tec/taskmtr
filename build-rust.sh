#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd "$(dirname "$0")"
test "$(uname -s)" = Linux
tmp=$(mktemp -d ./rust-build.XXXXXXXX)
trap 'rm -f "$tmp/libcollector.a" "$tmp/_taskmtr.abi3.so"; rmdir "$tmp"' EXIT
include=${PYTHON_INCLUDE:-$(python3 -c 'import sysconfig; print(sysconfig.get_path("include"))')}
rustc --edition=2021 --crate-type staticlib -C opt-level=3 -C relocation-model=pic -C lto=fat -C codegen-units=1 collector.rs -o "$tmp/libcollector.a"
cc -O2 -fPIC -shared -I"$include" bridge.c "$tmp/libcollector.a" -Wl,--gc-sections,--exclude-libs,ALL -ldl -lpthread -lm -s -o "$tmp/_taskmtr.abi3.so"
mv "$tmp/_taskmtr.abi3.so" _taskmtr.abi3.so
