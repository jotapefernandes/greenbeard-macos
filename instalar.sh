#!/bin/bash
# Instala/atualiza o Greenbeard.
#
# Instalar direto do GitHub: use o comando do README (baixa o atualizar.sh da release e confere a assinatura
# como administrador antes de rodar). Rodar este arquivo pela internet faz a mesma coisa.
#
#   ./instalar.sh                 instala a partir desta pasta (pede a senha de administrador uma vez)
#   ./instalar.sh --refazer-app   idem, refazendo o Greenbeard.app (aí o macOS pede a permissão de novo)
#   instalar.sh --sistema         (como root) só a parte protegida: programa, ambiente Python e o .app
#   instalar.sh --usuario         (como você) só a sua parte: abrir com o Mac e reabrir o app
#
# Segurança: o programa e o ambiente Python ficam em /Library/Application Support/Greenbeard, do root e só
# leitura para os outros. Assim, nenhum outro programa do seu usuário consegue trocar o código do Greenbeard
# e "herdar" a permissão de Acessibilidade. Seus ajustes ficam em ~/Library/Application Support/Greenbeard.
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
ORIGEM="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || pwd)"
REPO="jotapefernandes/greenbeard-macos"
SISTEMA="/Library/Application Support/Greenbeard"
APP="/Applications/Greenbeard.app"
ROTULO="local.greenbeard"
AJUDANTE="local.greenbeard.atualizador"
MODO="${1:-}"

# Instalação pela internet, como root (o mesmo texto do README). Tudo acontece numa pasta só do root: ninguém
# troca o arquivo entre a conferência e a execução.
BOOT_INTERNET='set -euo pipefail; export HOME=/var/root PATH=/usr/bin:/bin:/usr/sbin:/sbin; t="$(mktemp -d /private/var/tmp/greenbeard-web.XXXXXX)"; trap "rm -rf \"\$t\"" EXIT; cd "$t"; u=https://github.com/jotapefernandes/greenbeard-macos/releases/latest/download; /usr/bin/curl -q --proto =https --proto-redir =https --tlsv1.2 -fsSL -o atualizar.sh "$u/atualizar.sh" -o atualizar.sh.sig "$u/atualizar.sh.sig"; echo "greenbeard ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBSoxQOEpOdmLixIsXIxdTkIMB7DkOQejZXTnR2Eyf1Q" > chave; ssh-keygen -Y verify -f chave -I greenbeard -n file -s atualizar.sh.sig < atualizar.sh; /bin/bash atualizar.sh --instalar-para "$1"'

# Instalação desta pasta: o root primeiro copia a etapa para uma pasta só dele e confere, arquivo por arquivo,
# que é exatamente o que você copiou (hash calculado antes de pedir a senha). Assim, outro programa do seu
# usuário não troca nada na etapa enquanto a janela de senha está aberta.
lista_hashes() { ( cd "$1" && find . -type f -print | LC_ALL=C sort | while IFS= read -r f; do shasum -a 256 "$f"; done ); }
BOOT_LOCAL='set -euo pipefail; umask 022; export HOME=/var/root PATH=/usr/bin:/bin:/usr/sbin:/sbin REFAZER="$3"; d="$(mktemp -d /private/var/tmp/greenbeard-raiz.XXXXXX)"; trap "rm -rf \"\$d\"" EXIT; cp -R "$1/." "$d/"; chown -R root:wheel "$d"; chmod -R go-w "$d"; if [ -n "$(find "$d" -mindepth 1 ! -type f ! -type d)" ]; then echo "Greenbeard: atalho ou arquivo especial na etapa. Instalação cancelada." >&2; exit 1; fi; atual="$( (cd "$d" && find . -type f -print | LC_ALL=C sort | while IFS= read -r f; do shasum -a 256 "$f"; done) )"; if [ "$atual" != "$2" ]; then echo "Greenbeard: os arquivos mudaram depois da cópia. Instalação cancelada." >&2; exit 1; fi; cd /; /bin/bash "$d/instalar.sh" --sistema'

# roda um comando como administrador: sudo no Terminal; janela de senha do macOS quando não há Terminal
como_admin() {
  if [ "$(id -u)" = "0" ]; then "$@"
  elif sudo -n true 2>/dev/null || { : >/dev/tty; } 2>/dev/null; then sudo "$@"  # há um Terminal para a senha
  else
    osascript - "$@" <<'APPLESCRIPT'
on run argv
  set cmd to ""
  repeat with a in argv
    set cmd to cmd & quoted form of (a as text) & " "
  end repeat
  do shell script cmd with administrator privileges with prompt "O Greenbeard precisa da senha de administrador para instalar com segurança."
end run
APPLESCRIPT
  fi
}

# ───────────── pela internet (sem os arquivos do projeto ao lado) ─────────────
if [ -z "$MODO" ] && [ ! -f "$ORIGEM/codigo/greenbeard.py" ]; then
  echo "🏴‍☠️ Greenbeard — instalando a última versão (assinatura conferida) / installing the latest signed version…"
  if ! xcode-select -p >/dev/null 2>&1; then
    echo "Precisa das Ferramentas de Linha de Comando da Apple (grátis). A janela de instalação vai abrir:"
    echo "Apple Command Line Tools are required (free). The installer window will open:"
    xcode-select --install 2>/dev/null || true
    echo "Quando terminar, rode este comando de novo. / When it finishes, run this command again."
    exit 1
  fi
  # como root: baixa o atualizar.sh ASSINADO da última release numa pasta só do root, confere a assinatura e
  # só então roda (ele baixa o pacote, confere a assinatura de novo e instala). Nada vem do "main" sem assinatura.
  sudo /bin/bash -c "$BOOT_INTERNET" greenbeard "$(id -un)"
  exit $?
fi

# ───────────── parte do sistema (root) ─────────────
parte_sistema() {
  [ "$(id -u)" = "0" ] || { echo "--sistema precisa de root" >&2; exit 1; }
  umask 022
  cd /   # a pasta de onde veio a chamada pode estar fora do alcance do root (ex.: ~/Documents)
  export HOME=/var/root TMPDIR=/private/var/tmp
  local origem="$ORIGEM"
  install -d -o root -g wheel -m 755 "$SISTEMA" "$SISTEMA/barra"
  # 1) ambiente Python próprio (Python da Apple), versões fixas do PyObjC
  if ! "$SISTEMA/venv/bin/python" -I -c "import AppKit, Quartz" >/dev/null 2>&1; then
    rm -rf "$SISTEMA/venv"
    /usr/bin/python3 -I -m venv "$SISTEMA/venv"
    # com o Python 3.9 da Apple, cada pacote é conferido pelo hash exato do arquivo publicado no PyPI
    local req
    req="$(mktemp /private/var/tmp/greenbeard-req.XXXXXX)"
    if "$SISTEMA/venv/bin/python" -I -c 'import sys; sys.exit(sys.version_info[:2] != (3, 9))'; then
      cat > "$req" <<'REQ'
pyobjc-core==11.1 --hash=sha256:4a99e6558b48b8e47c092051e7b3be05df1c8d0617b62f6fa6a316c01902d157
pyobjc-framework-Cocoa==11.1 --hash=sha256:bbee71eeb93b1b31ffbac8560b59a0524a8a4b90846a260d2c4f2188f3d4c721
pyobjc-framework-Quartz==11.1 --hash=sha256:9b1f451ddb5243d8d6316af55f240a02b0fffbfe165bff325628bf73f3df7f44
REQ
    else
      printf '%s\n' "pyobjc-core==11.1" "pyobjc-framework-Cocoa==11.1" "pyobjc-framework-Quartz==11.1" > "$req"
    fi
    "$SISTEMA/venv/bin/python" -I -m pip install --isolated --no-cache-dir -q --disable-pip-version-check \
      --only-binary :all: -r "$req"
    rm -f "$req"
  fi
  # 2) programa, ícones da barra e o atualizador
  install -o root -g wheel -m 644 "$origem/codigo/greenbeard.py" "$SISTEMA/greenbeard.py"
  install -o root -g wheel -m 644 "$origem"/icone/barra/*.png "$SISTEMA/barra/"
  install -o root -g wheel -m 755 "$origem/atualizar.sh" "$SISTEMA/atualizar.sh"
  chown -R root:wheel "$SISTEMA"
  chmod -R go-w "$SISTEMA"
  # 3) ajudante de atualização: um serviço do sistema que só sabe instalar a versão assinada mais nova.
  #    O app pede uma atualização criando um arquivo em pedido/ (só usuários do Mac podem escrever ali; o conteúdo
  #    é ignorado). Assim, depois da primeira instalação, atualizar não pede mais senha.
  install -d -o root -g staff -m 1770 "$SISTEMA/pedido"
  local plist_ajudante="/Library/LaunchDaemons/$AJUDANTE.plist"
  local novo_plist
  novo_plist="$(cat <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$AJUDANTE</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$SISTEMA/atualizar.sh</string><string>--pedido</string></array>
  <key>WatchPaths</key><array><string>$SISTEMA/pedido</string></array>
  <key>ThrottleInterval</key><integer>20</integer>
  <key>StandardOutPath</key><string>/Library/Logs/Greenbeard-atualizador.log</string>
  <key>StandardErrorPath</key><string>/Library/Logs/Greenbeard-atualizador.log</string>
</dict>
</plist>
PLIST
)"
  if [ "$(cat "$plist_ajudante" 2>/dev/null)" != "$novo_plist" ]; then
    printf '%s\n' "$novo_plist" > "$plist_ajudante"
    chown root:wheel "$plist_ajudante"; chmod 644 "$plist_ajudante"
    # quando quem instala é o próprio ajudante, não dá para recarregá-lo agora: vale a partir do próximo início do Mac
    if [ -z "${GREENBEARD_AJUDANTE:-}" ]; then
      launchctl bootout "system/$AJUDANTE" 2>/dev/null || true
      launchctl bootstrap system "$plist_ajudante"
    fi
  elif [ -z "${GREENBEARD_AJUDANTE:-}" ] && ! launchctl print "system/$AJUDANTE" >/dev/null 2>&1; then
    launchctl bootstrap system "$plist_ajudante"
  fi
  local log_aj=/Library/Logs/Greenbeard-atualizador.log
  [ -L "$log_aj" ] && rm -f "$log_aj"   # nunca seguir um atalho como root
  touch "$log_aj"; chmod 644 "$log_aj"
  # 4) o .app — só quando o lançador ou o ícone mudam (refazer pede a permissão de Acessibilidade de novo)
  local assinatura
  assinatura="$(cat "$origem/codigo/lancador.c" "$origem/icone/AppIcon.icns" | shasum -a 256 | cut -d' ' -f1)"
  if [ "${REFAZER:-}" = "1" ] || [ "$(cat "$APP/Contents/Resources/lancador.sha" 2>/dev/null)" != "$assinatura" ] \
     || [ "$(stat -f %u "$APP" 2>/dev/null)" != "0" ]; then
    local obra versao novo
    versao="$(grep -m1 '^VERSAO' "$origem/codigo/greenbeard.py" | cut -d'"' -f2)"
    # monta o app inteiro numa pasta temporária só do root e só depois o põe no lugar (com rename, que não
    # segue atalhos): /Applications aceita escrita do grupo admin, então nada de escrever direto lá
    obra="$(mktemp -d /private/var/tmp/greenbeard-app.XXXXXX)"
    novo="$obra/Greenbeard.app"
    install -d -o root -g wheel -m 755 "$novo/Contents/MacOS" "$novo/Contents/Resources"
    clang -O2 -Wall -o "$novo/Contents/MacOS/greenbeard" "$origem/codigo/lancador.c"
    install -o root -g wheel -m 644 "$origem/icone/AppIcon.icns" "$novo/Contents/Resources/AppIcon.icns"
    echo "$assinatura" > "$novo/Contents/Resources/lancador.sha"
    cat > "$novo/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Greenbeard</string>
  <key>CFBundleDisplayName</key><string>Greenbeard</string>
  <key>CFBundleIdentifier</key><string>$ROTULO</string>
  <key>CFBundleVersion</key><string>$versao</string>
  <key>CFBundleShortVersionString</key><string>$versao</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>greenbeard</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>LSUIElement</key><true/>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
</dict>
</plist>
PLIST
    chmod 755 "$novo/Contents/MacOS/greenbeard"; chmod 644 "$novo/Contents/Info.plist" "$novo/Contents/Resources/lancador.sha"
    # assinatura local com "hardened runtime": bloqueia injeção de bibliotecas no lançador
    codesign --force --options runtime -s - --identifier "$ROTULO" "$novo" >/dev/null 2>&1
    chown -R root:wheel "$novo"
    chmod -R go-w "$novo"
    rm -rf "$APP"
    /usr/bin/python3 -I -c 'import os, sys; os.rename(sys.argv[1], sys.argv[2])' "$novo" "$APP"
    rm -rf "$obra"
    touch "$APP"
    echo "App refeito: dê a permissão de Acessibilidade ao Greenbeard (só desta vez)."
  fi
}

# ───────────── parte do usuário ─────────────
fecha_rodando() {
  # só mata o PID se ele for mesmo o Greenbeard (o arquivo de PID poderia apontar para outro processo)
  local pid
  pid="$(cat "$1" 2>/dev/null || true)"
  [[ "$pid" =~ ^[0-9]+$ ]] || return 0
  if ps -p "$pid" -o command= 2>/dev/null | grep -q "greenbeard.py"; then
    kill "$pid" 2>/dev/null || true
    for _ in $(seq 1 50); do kill -0 "$pid" 2>/dev/null || break; sleep 0.1; done
  fi
}

parte_usuario() {
  [ "$(id -u)" != "0" ] || { echo "--usuario não roda como root" >&2; exit 1; }
  umask 077
  local dados="$HOME/Library/Application Support/Greenbeard"
  local agente="$HOME/Library/LaunchAgents/$ROTULO.plist"
  local uid_gui="gui/$(id -u)"
  # migração do antigo "Mouse" (versões de 2026-12-04)
  if [ -f "$HOME/Library/LaunchAgents/local.mouse.menubar.plist" ]; then
    launchctl bootout "$uid_gui/local.mouse.menubar" 2>/dev/null || true
    rm -f "$HOME/Library/LaunchAgents/local.mouse.menubar.plist"
  fi
  if [ -d "$HOME/Library/Application Support/Mouse" ]; then
    fecha_rodando "$HOME/Library/Application Support/Mouse/mouse.pid"
    [ -d "$dados" ] || mv "$HOME/Library/Application Support/Mouse" "$dados"
  fi
  if [ -f "$HOME/Library/Logs/Mouse.log" ] && [ ! -f "$HOME/Library/Logs/Greenbeard.log" ]; then
    mv "$HOME/Library/Logs/Mouse.log" "$HOME/Library/Logs/Greenbeard.log"
  fi
  rm -rf "$HOME/Applications/Mouse.app"
  # seus dados: só você lê; o programa antigo que ficava aqui (alterável) sai
  fecha_rodando "$dados/mouse.pid"
  mkdir -p "$dados"
  chmod 700 "$dados"
  rm -rf "$dados/venv" "$dados/greenbeard.py" "$dados/mouse_menubar.py" "$dados/barra"
  # app refeito (assinatura nova): o macOS trata como outro app, então o Greenbeard pede a permissão de novo
  local cdhash; cdhash="$(codesign -dvvv "$APP" 2>&1 | sed -n 's/^CDHash=//p' | head -1)"
  if [ -n "$cdhash" ] && [ "$cdhash" != "$(cat "$dados/app.cdhash" 2>/dev/null)" ]; then
    [ -f "$dados/config.json" ] && /usr/bin/python3 -I -c 'import json,sys
p=sys.argv[1]; d=json.load(open(p)); d["pediu_permissao"]=False; json.dump(d, open(p, "w"), indent=2, ensure_ascii=False)' "$dados/config.json" || true
    echo "$cdhash" > "$dados/app.cdhash"
  fi
  touch "$HOME/Library/Logs/Greenbeard.log"
  chmod 600 "$HOME/Library/Logs/Greenbeard.log"
  # abrir junto com o Mac (e voltar sozinho se travar)
  fecha_rodando "$dados/mouse.pid"
  mkdir -p "$HOME/Library/LaunchAgents"
  cat > "$agente" <<PLIST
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
  chmod 644 "$agente"
  launchctl bootout "$uid_gui/$ROTULO" 2>/dev/null || true
  fecha_rodando "$dados/mouse.pid"
  launchctl bootstrap "$uid_gui" "$agente" 2>/dev/null || { sleep 2; launchctl bootstrap "$uid_gui" "$agente"; }
  echo "Greenbeard $(grep -m1 '^VERSAO' "$SISTEMA/greenbeard.py" | cut -d'"' -f2) instalado e rodando."
}

case "$MODO" in
  --sistema) parte_sistema ;;
  --usuario) parte_usuario ;;
  ""|--refazer-app)
    [ "$(id -u)" != "0" ] || { echo "Rode sem sudo: o instalador pede a senha quando precisa." >&2; exit 1; }
    REFAZER=0; [ "$MODO" = "--refazer-app" ] && REFAZER=1
    # o administrador não pode ler pastas protegidas como ~/Documents: copia só o necessário para uma pasta temporária
    ETAPA="$(mktemp -d /private/var/tmp/greenbeard.XXXXXX)"
    trap 'rm -rf "$ETAPA"' EXIT
    ( cd "$ORIGEM" && tar -cf - instalar.sh atualizar.sh codigo/greenbeard.py codigo/lancador.c \
        icone/AppIcon.icns icone/barra/*.png ) | tar -xf - -C "$ETAPA"
    HASHES="$(lista_hashes "$ETAPA")"
    ( cd / && como_admin /bin/bash -c "$BOOT_LOCAL" greenbeard "$ETAPA" "$HASHES" "$REFAZER" )
    parte_usuario ;;
  *) echo "Uso: instalar.sh [--refazer-app]" >&2; exit 2 ;;
esac
