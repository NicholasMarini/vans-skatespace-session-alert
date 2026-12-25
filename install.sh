#!/bin/bash
# Start the checker now and at every login. Safe to run again.
# To stop it for good: ./install.sh --remove
set -euo pipefail
cd "$(dirname "$0")"
dir=$(pwd)
label=local.skate-alert
plist="$HOME/Library/LaunchAgents/$label.plist"

launchctl bootout "gui/$UID/$label" 2>/dev/null || true
if [[ "${1:-}" == --remove ]]; then
  rm -f "$plist"
  echo "Removed."
  exit
fi

# ntfy topics are public to anyone who knows the name, so use an unguessable one.
[[ -s topic.txt ]] || echo "skate-$(openssl rand -hex 8)" > topic.txt

cat > "$plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key><array>
    <string>/usr/bin/python3</string><string>-u</string><string>$dir/skate_alert.py</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>StartInterval</key><integer>120</integer>
  <key>StandardOutPath</key><string>$dir/skate-alert.log</string>
  <key>StandardErrorPath</key><string>$dir/skate-alert.log</string>
</dict></plist>
PLIST
launchctl bootstrap "gui/$UID" "$plist"
echo "Running. Subscribe to this topic in the ntfy app: $(cat topic.txt)"
