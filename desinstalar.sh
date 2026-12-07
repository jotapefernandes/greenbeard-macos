#!/bin/bash
# Remove o Greenbeard: para o app, tira do início automático e apaga o .app, o programa e os seus ajustes.
# Pela internet: curl -fsSL https://raw.githubusercontent.com/jotapefernandes/greenbeard-macos/main/desinstalar.sh | bash
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
DADOS="$HOME/Library/Application Support/Greenbeard"
launchctl bootout "gui/$(id -u)/local.greenbeard" 2>/dev/null
PID="$(cat "$DADOS/mouse.pid" 2>/dev/null)"
if [[ "$PID" =~ ^[0-9]+$ ]] && ps -p "$PID" -o command= 2>/dev/null | grep -q "greenbeard.py"; then
  kill "$PID" 2>/dev/null
fi
rm -f "$HOME/Library/LaunchAgents/local.greenbeard.plist"
rm -rf "$DADOS"
# a parte protegida (programa e .app) é do administrador
if [ -e "/Applications/Greenbeard.app" ] || [ -e "/Library/Application Support/Greenbeard" ]; then
  if { : >/dev/tty; } 2>/dev/null; then
    sudo rm -rf "/Applications/Greenbeard.app" "/Library/Application Support/Greenbeard"
  else
    osascript -e 'do shell script "rm -rf /Applications/Greenbeard.app \"/Library/Application Support/Greenbeard\"" with administrator privileges with prompt "Remover o Greenbeard"'
  fi
fi
echo "Greenbeard removido. (O registro fica em ~/Library/Logs/Greenbeard.log.)"
