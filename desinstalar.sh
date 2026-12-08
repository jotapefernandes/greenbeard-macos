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
# a parte protegida (programa, .app e o ajudante de atualização) é do administrador
REMOVER_SISTEMA='launchctl bootout system/local.greenbeard.atualizador 2>/dev/null
rm -f /Library/LaunchDaemons/local.greenbeard.atualizador.plist /Library/Logs/Greenbeard-atualizador.log
rm -rf /Applications/Greenbeard.app "/Library/Application Support/Greenbeard"'
if [ -e "/Applications/Greenbeard.app" ] || [ -e "/Library/Application Support/Greenbeard" ] \
   || [ -e /Library/LaunchDaemons/local.greenbeard.atualizador.plist ]; then
  if { : >/dev/tty; } 2>/dev/null; then
    sudo /bin/bash -c "$REMOVER_SISTEMA"
  else
    osascript - "$REMOVER_SISTEMA" <<'APPLESCRIPT'
on run argv
  do shell script "/bin/bash -c " & quoted form of (item 1 of argv) with administrator privileges with prompt "Remover o Greenbeard"
end run
APPLESCRIPT
  fi
fi
echo "Greenbeard removido. (O registro fica em ~/Library/Logs/Greenbeard.log.)"
