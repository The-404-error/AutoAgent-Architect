#!/bin/sh
set -eu
repo=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
prefix=${AUTOAGENT_INSTALL_DIR:-"$HOME/.local/share/autoagent-architect"}
python3 -c 'import sys, sqlite3; assert sys.version_info >= (3, 11), "需要 Python 3.11 或以上"'
if [ -e "$prefix" ] || [ -L "$prefix" ]; then
    printf '%s\n' "安装路径已存在：$prefix" >&2
    exit 1
fi
umask 077
mkdir -p -- "$(dirname -- "$prefix")"
mkdir -- "$prefix"
touch "$prefix/.autoagent-install"
cp -R -- "$repo/autoagent" "$repo/examples" "$prefix/"
printf '%s\n' "已安装：$prefix" "进入该目录并运行 python3 -m autoagent --help。"
