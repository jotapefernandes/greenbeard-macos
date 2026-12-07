#!/bin/bash
# Instala/atualiza o Greenbeard.
# - O programa (codigo/greenbeard.py) fica em ~/Library/Application Support/Greenbeard: atualizar ele NÃO mexe
#   no app, então a permissão de Acessibilidade continua valendo.
# - /Applications/Greenbeard.app (só barra de menus, sem Dock) só é refeito se não existir ou se o lançador/ícone
#   mudar (aí o macOS pede a permissão de novo). Para forçar: ./instalar.sh --refazer-app
# - LaunchAgent: abre quando você liga o Mac e reabre sozinho se travar (mas não se você escolher Sair).
# - Na primeira vez, migra tudo do antigo "Mouse" (ajustes, estatísticas, registro) e remove o Mouse.app.
#
# Instalar direto do GitHub (um comando no Terminal):
#   curl -fsSL https://raw.githubusercontent.com/jotapefernandes/greenbeard-macos/main/instalar.sh | bash
set -e
ORIGEM="$(cd "$(dirname "$0")" 2>/dev/null && pwd || pwd)"

# Rodando pela internet (sem os arquivos do projeto ao lado): baixa a última versão e instala a partir dela
if [ ! -f "$ORIGEM/codigo/greenbeard.py" ]; then
  REPO="jotapefernandes/greenbeard-macos"
  echo "🏴‍☠️ Greenbeard — baixando a última versão / downloading the latest version…"
  if ! xcode-select -p >/dev/null 2>&1; then
    echo "Precisa das Ferramentas de Linha de Comando da Apple (grátis). A janela de instalação vai abrir:"
    echo "Apple Command Line Tools are required (free). The installer window will open:"
    xcode-select --install 2>/dev/null || true
    echo "Quando terminar, rode este comando de novo. / When it finishes, run this command again."
    exit 1
  fi
  PACOTE="$(curl -fsSL -A Greenbeard-installer "https://api.github.com/repos/$REPO/releases/latest" \
            | /usr/bin/python3 -c 'import json,sys; print(json.load(sys.stdin)["tarball_url"])' 2>/dev/null \
            || echo "https://github.com/$REPO/archive/refs/heads/main.tar.gz")"
  PASTA="$(mktemp -d -t greenbeard)"
  curl -fsSL -A Greenbeard-installer -o "$PASTA/pacote.tar.gz" "$PACOTE"
  tar -xzf "$PASTA/pacote.tar.gz" -C "$PASTA"
  exec /bin/bash "$(ls -d "$PASTA"/*/ | head -1)instalar.sh"
fi
SUPORTE="$HOME/Library/Application Support/Greenbeard"
APP="/Applications/Greenbeard.app"
ROTULO="local.greenbeard"
AGENTE="$HOME/Library/LaunchAgents/$ROTULO.plist"
VERSAO="$(grep -m1 '^VERSAO' "$ORIGEM/codigo/greenbeard.py" | cut -d'"' -f2)"
UID_GUI="gui/$(id -u)"

# 0) Migração do antigo "Mouse" (só acontece uma vez)
ANTIGO="$HOME/Library/Application Support/Mouse"
if [ -f "$HOME/Library/LaunchAgents/local.mouse.menubar.plist" ]; then
  launchctl bootout "$UID_GUI/local.mouse.menubar" 2>/dev/null || true
  rm -f "$HOME/Library/LaunchAgents/local.mouse.menubar.plist"
fi
if [ -d "$ANTIGO" ]; then
  PID_ANTIGO="$(cat "$ANTIGO/mouse.pid" 2>/dev/null || true)"
  [ -n "$PID_ANTIGO" ] && kill "$PID_ANTIGO" 2>/dev/null || true
  sleep 1
  if [ ! -d "$SUPORTE" ]; then
    mv "$ANTIGO" "$SUPORTE"
    rm -f "$SUPORTE/mouse_menubar.py" "$SUPORTE/mouse.pid" "$SUPORTE/mouse.lock"
  fi
fi
if [ -f "$HOME/Library/Logs/Mouse.log" ] && [ ! -f "$HOME/Library/Logs/Greenbeard.log" ]; then
  mv "$HOME/Library/Logs/Mouse.log" "$HOME/Library/Logs/Greenbeard.log"
fi
rm -rf "/Applications/Mouse.app" "$HOME/Applications/Mouse.app"

# 1) Ambiente Python próprio (Python da Apple, que não muda com o Anaconda)
if ! "$SUPORTE/venv/bin/python" -c "import AppKit, Quartz" >/dev/null 2>&1; then
  mkdir -p "$SUPORTE"
  rm -rf "$SUPORTE/venv"
  /usr/bin/python3 -m venv "$SUPORTE/venv"
  "$SUPORTE/venv/bin/pip" install -q --upgrade pip
  "$SUPORTE/venv/bin/pip" install -q pyobjc-core pyobjc-framework-Cocoa pyobjc-framework-Quartz
fi

# 2) Fecha a versão que está rodando e copia o programa
PID="$(cat "$SUPORTE/mouse.pid" 2>/dev/null || true)"
[ -n "$PID" ] && kill "$PID" 2>/dev/null || true
# espera a cópia antiga fechar de verdade (senão a nova acha que "já está rodando" e sai)
for _ in $(seq 1 50); do { [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; } || break; sleep 0.1; done
mkdir -p "$SUPORTE"
cp "$ORIGEM/codigo/greenbeard.py" "$SUPORTE/greenbeard.py"
mkdir -p "$SUPORTE/barra"
cp "$ORIGEM"/icone/barra/*.png "$SUPORTE/barra/"  # ícones da barra de menus (fora do app: trocar não pede permissão)

# 3) O .app — só quando precisa
[ "$ORIGEM/codigo/greenbeard_lancador" -nt "$ORIGEM/codigo/lancador.c" ] || \
  clang -O2 -o "$ORIGEM/codigo/greenbeard_lancador" "$ORIGEM/codigo/lancador.c"
ASSINATURA="$(cat "$ORIGEM/codigo/lancador.c" "$ORIGEM/icone/AppIcon.icns" | shasum | cut -d' ' -f1)"
if [ "$1" = "--refazer-app" ] || [ "$(cat "$APP/Contents/Resources/lancador.sha" 2>/dev/null)" != "$ASSINATURA" ]; then
  rm -rf "$APP"
  mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
  cp "$ORIGEM/codigo/greenbeard_lancador" "$APP/Contents/MacOS/greenbeard"
  cp "$ORIGEM/icone/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"
  chmod +x "$APP/Contents/MacOS/greenbeard"
  echo "$ASSINATURA" > "$APP/Contents/Resources/lancador.sha"
  cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Greenbeard</string>
  <key>CFBundleDisplayName</key><string>Greenbeard</string>
  <key>CFBundleIdentifier</key><string>$ROTULO</string>
  <key>CFBundleVersion</key><string>3.2</string>
  <key>CFBundleShortVersionString</key><string>3.2</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>greenbeard</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>LSUIElement</key><true/>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
</dict>
</plist>
PLIST
  codesign --force --deep -s - --identifier "$ROTULO" "$APP" >/dev/null 2>&1 || true
  touch "$APP"
  echo "App refeito: dê a permissão de Acessibilidade ao Greenbeard (só desta vez)."
fi

# 4) Ligar junto com o Mac (e voltar sozinho se travar)
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$AGENTE" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$ROTULO</string>
  <key>ProgramArguments</key>
  <array><string>$APP/Contents/MacOS/greenbeard</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ThrottleInterval</key><integer>10</integer>
</dict>
</plist>
PLIST
launchctl bootout "$UID_GUI/$ROTULO" 2>/dev/null || true
PID="$(cat "$SUPORTE/mouse.pid" 2>/dev/null || true)"
for _ in $(seq 1 50); do { [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; } || break; sleep 0.1; done
launchctl bootstrap "$UID_GUI" "$AGENTE" 2>/dev/null || { sleep 2; launchctl bootstrap "$UID_GUI" "$AGENTE"; }
echo "Greenbeard $VERSAO instalado e rodando."
