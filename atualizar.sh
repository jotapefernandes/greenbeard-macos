#!/bin/bash
# Baixa, confere a assinatura e instala uma versão do Greenbeard publicada no GitHub. Roda como administrador.
#
#   atualizar.sh                       atualiza (só aceita versão MAIS NOVA que a instalada)
#   atualizar.sh --instalar-para USER  primeira instalação (o "curl … | sudo bash" do README)
#   atualizar.sh --pedido              chamado pelo ajudante do sistema quando o app pede (sem senha)
#
# Segurança:
# - O pacote só é instalado se a assinatura bater com a chave pública abaixo (só quem tem a chave privada
#   do autor consegue publicar uma versão que este script aceite, mesmo que alguém mexa no GitHub).
# - Tudo é baixado e conferido numa pasta temporária do root, que outros programas do usuário não alteram.
# - Só https, só endereços do repositório oficial; nada de voltar para versão mais velha numa atualização.
# tudo fica dentro de main(): o bash lê o script inteiro antes de começar, então a própria atualização pode
# trocar este arquivo sem bagunçar a execução
main() {
set -euo pipefail
umask 022
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
# o HOME de quem chamou (sudo pode mantê-lo) não vale aqui: nada de ~/.curlrc ou outra configuração do usuário
export HOME=/var/root
unset CURL_HOME XDG_CONFIG_HOME SSL_CERT_FILE SSL_CERT_DIR CURL_CA_BUNDLE
REPO="jotapefernandes/greenbeard-macos"
CHAVE='greenbeard namespaces="file" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBSoxQOEpOdmLixIsXIxdTkIMB7DkOQejZXTnR2Eyf1Q greenbeard-release'
SISTEMA="/Library/Application Support/Greenbeard"
# -q PRECISA ser o primeiro argumento: o curl ignora qualquer .curlrc (que poderia mandar o root baixar/enviar
# outros arquivos)
CURL=(/usr/bin/curl -q --proto '=https' --proto-redir '=https' --tlsv1.2 -fsSL -m 120 --max-filesize 50000000 -A Greenbeard-updater)

[ "$(id -u)" = "0" ] || { echo "Rode como administrador (sudo)." >&2; exit 1; }
PARA=""
if [ "${1:-}" = "--pedido" ]; then
  # o conteúdo do pedido é ignorado: ele só diz "procure uma atualização". Sem pedido, nada a fazer
  # (o ajudante também é acordado quando a gente limpa a pasta).
  local pedidos="$SISTEMA/pedido"
  [ -n "$(find "$pedidos" -mindepth 1 -maxdepth 1 2>/dev/null | head -1)" ] || exit 0
  find "$pedidos" -mindepth 1 -maxdepth 1 -exec rm -rf {} + 2>/dev/null || true
  # no máximo uma consulta por minuto (qualquer usuário pode deixar pedidos; o GitHub limita as consultas)
  local marca="$SISTEMA/.ultimo_pedido" agora
  agora="$(date +%s)"
  # só dígitos entram na conta: o bash executa comandos escondidos dentro de $(( )) se o texto vier estranho
  local antes; antes="$(head -c 20 "$marca" 2>/dev/null | tr -cd '0-9')"
  if [ -n "$antes" ] && [ $(( agora - 10#$antes )) -lt 60 ] && [ $(( agora - 10#$antes )) -ge 0 ]; then exit 0; fi
  echo "$agora" > "$marca"
  echo "$(date '+%Y-%m-%d %H:%M:%S') pedido de atualização"
  export GREENBEARD_AJUDANTE=1
elif [ "${1:-}" = "--instalar-para" ]; then
  PARA="${2:-}"
  id -u "$PARA" >/dev/null 2>&1 && [ "$(id -u "$PARA")" != "0" ] || { echo "Usuário inválido: $PARA" >&2; exit 1; }
  if ! xcode-select -p >/dev/null 2>&1; then
    echo "Precisa das Ferramentas de Linha de Comando da Apple. Rode: xcode-select --install — e depois este comando de novo." >&2
    echo "Apple Command Line Tools are required. Run: xcode-select --install — then run this command again." >&2
    exit 1
  fi
fi

TMP="$(mktemp -d /private/var/tmp/greenbeard.XXXXXX)"   # do root, 700
trap 'rm -rf "$TMP"' EXIT

# 1) qual é a última versão e onde estão o pacote e a assinatura
"${CURL[@]}" -o "$TMP/release.json" "https://api.github.com/repos/$REPO/releases/latest"
# (o Python vai num arquivo: o bash 3.2 do macOS não entende heredoc dentro de "< <(…)")
cat > "$TMP/ler_release.py" <<'PY'
import json, re, sys
dados = json.load(open(sys.argv[1]))
repo = sys.argv[2]
versao = str(dados.get("tag_name", "")).lstrip("v")
assert re.fullmatch(r"\d+(\.\d+){0,2}", versao), "versão estranha"
base = f"https://github.com/{repo}/releases/download/"
urls = {a.get("name"): a.get("browser_download_url", "") for a in dados.get("assets", [])}
pacote = urls.get(f"greenbeard-{versao}.tar.gz", "")
assinatura = urls.get(f"greenbeard-{versao}.tar.gz.sig", "")
assert pacote.startswith(base) and assinatura.startswith(base), "release sem pacote assinado"
print(versao, pacote, assinatura)
PY
LIDO="$(/usr/bin/python3 -I "$TMP/ler_release.py" "$TMP/release.json" "$REPO")"
read -r VERSAO URL_PACOTE URL_ASSINATURA <<< "$LIDO"
[ -n "${URL_ASSINATURA:-}" ] || { echo "Não achei uma versão assinada no GitHub." >&2; exit 1; }

# 2) nada de voltar versão (numa atualização)
if [ -z "$PARA" ] && [ -f "$SISTEMA/greenbeard.py" ]; then
  ATUAL="$(grep -m1 '^VERSAO' "$SISTEMA/greenbeard.py" | cut -d'"' -f2)"
  if ! /usr/bin/python3 -I -c 'import sys
n = lambda v: tuple(int(x) for x in v.split("."))
sys.exit(0 if n(sys.argv[1]) > n(sys.argv[2]) else 1)' "$VERSAO" "$ATUAL"; then
    echo "Já está na versão $ATUAL (GitHub: $VERSAO). Nada a fazer."
    exit 0
  fi
fi

# 3) baixa e confere a assinatura
"${CURL[@]}" -o "$TMP/pacote.tar.gz" "$URL_PACOTE"
"${CURL[@]}" -o "$TMP/pacote.tar.gz.sig" "$URL_ASSINATURA"
echo "$CHAVE" > "$TMP/chave"
ssh-keygen -Y verify -f "$TMP/chave" -I greenbeard -n file -s "$TMP/pacote.tar.gz.sig" < "$TMP/pacote.tar.gz" >/dev/null \
  || { echo "ASSINATURA INVÁLIDA — a atualização foi recusada." >&2; exit 1; }

# 4) extrai (sem caminhos absolutos nem '..') e instala
mkdir "$TMP/x"
tar -xzf "$TMP/pacote.tar.gz" -C "$TMP/x" --no-same-owner
ORIGEM="$(find "$TMP/x" -mindepth 1 -maxdepth 1 -type d | head -1)"
[ -f "$ORIGEM/instalar.sh" ] || { echo "Pacote sem instalar.sh" >&2; exit 1; }
# a versão que vale é a que está DENTRO do pacote assinado (o nome da release no GitHub não é assinado):
# assim ninguém republica um pacote antigo com um número novo
DENTRO="$(grep -m1 '^VERSAO' "$ORIGEM/codigo/greenbeard.py" | cut -d'"' -f2)"
[ "$DENTRO" = "$VERSAO" ] || { echo "Pacote diz ser $DENTRO, mas a release diz $VERSAO — recusado." >&2; exit 1; }
chmod -R go-w "$TMP/x"
chmod 755 "$TMP" "$TMP/x"   # o usuário pode ler (para a parte dele), mas não alterar
/bin/bash "$ORIGEM/instalar.sh" --sistema
if [ -n "$PARA" ]; then
  launchctl asuser "$(id -u "$PARA")" sudo -H -u "$PARA" /bin/bash "$ORIGEM/instalar.sh" --usuario
fi
echo "Greenbeard $VERSAO instalado (assinatura conferida)."
}
main "$@"
