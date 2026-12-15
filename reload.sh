#!/bin/sh
set -eu

config="${REX_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/rex/init.lua}"
marker="-- rex-claude-find reloaded"

# The Rex app refetches shortcuts and actions only when init.lua's contents change.
grep -v "^$marker" "$config" >"$config.tmp" || true
printf '%s %s\n' "$marker" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >>"$config.tmp"
mv "$config.tmp" "$config"
rex config reload
