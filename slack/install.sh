#!/bin/sh
set -eu

label="com.razkevich.rex-claude-find.slack"
plist="$HOME/Library/LaunchAgents/$label.plist"
log="$HOME/Library/Logs/rex-claude-find-slack.log"
script="$(cd "$(dirname "$0")" && pwd)/open_in_rex.py"

if [ "${1:-}" = "--uninstall" ]; then
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  rm -f "$plist"
  echo "removed $label"
  exit 0
fi

for tool in uv rex; do
  command -v "$tool" >/dev/null 2>&1 || { echo "missing dependency: $tool" >&2; exit 1; }
done
for service in rex-claude-find-slack-app rex-claude-find-slack-bot; do
  security find-generic-password -s "$service" >/dev/null 2>&1 || {
    echo "missing Keychain item $service; see slack/README.md" >&2
    exit 1
  }
done

# launchd starts with a bare PATH, and rex lives inside the Rex app bundle.
path="$(dirname "$(command -v rex)"):$(dirname "$(command -v uv)"):/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

mkdir -p "$(dirname "$plist")" "$(dirname "$log")"
cat >"$plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key>
  <array>
    <string>$(command -v uv)</string>
    <string>run</string>
    <string>--script</string>
    <string>$script</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>$path</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>30</integer>
  <key>StandardOutPath</key><string>$log</string>
  <key>StandardErrorPath</key><string>$log</string>
</dict>
</plist>
EOF

launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$plist"
echo "started $label; log: $log"
