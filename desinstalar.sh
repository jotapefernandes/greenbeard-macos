#!/bin/bash
# Remove o Greenbeard: para o app, tira do início automático e apaga o .app, os ajustes e o ambiente Python.
launchctl bootout "gui/$(id -u)/local.greenbeard" 2>/dev/null
kill "$(cat "$HOME/Library/Application Support/Greenbeard/mouse.pid" 2>/dev/null)" 2>/dev/null
rm -f "$HOME/Library/LaunchAgents/local.greenbeard.plist"
rm -rf "/Applications/Greenbeard.app" "$HOME/Library/Application Support/Greenbeard"
echo "Greenbeard removido. (O registro fica em ~/Library/Logs/Greenbeard.log; o mouse.py original não foi tocado.)"
