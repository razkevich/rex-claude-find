#!/bin/sh
set -eu

repo=$(cd "$(dirname "$0")" && pwd)
config="${REX_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/rex/init.lua}"
line="dofile(\"$repo/claude_find.lua\").setup{ key = \"cmd+shift+f\" }"

for tool in rex python3 fzf rg; do
  command -v "$tool" >/dev/null 2>&1 || { echo "missing dependency: $tool" >&2; exit 1; }
done

mkdir -p "$(dirname "$config")"
touch "$config"
if grep -qF "$repo/claude_find.lua" "$config"; then
  echo "already installed in $config"
else
  printf '\n%s\n' "$line" >>"$config"
  echo "added to $config:"
  echo "  $line"
fi

"$repo/reload.sh"
