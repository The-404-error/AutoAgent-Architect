#!/bin/sh
set -eu
prefix=${AUTOAGENT_INSTALL_DIR:-"$HOME/.local/share/autoagent-architect"}
if [ -L "$prefix" ] || [ ! -f "$prefix/.autoagent-install" ] || [ -L "$prefix/.autoagent-install" ]; then
    printf '%s\n' "未发现安装标记：$prefix" >&2
    exit 1
fi
rm -rf -- "$prefix/autoagent" "$prefix/examples"
rm -- "$prefix/.autoagent-install"
rmdir -- "$prefix" 2>/dev/null || true
printf '%s\n' "已移除安装文件。用户数据库保留在 ~/.autoagent/。"
