#!/bin/bash
# Publica a versão atual no repositório público e cria a release assinada.
# Uso: ./publicar.sh   (precisa do gh logado e da chave ~/.ssh/greenbeard_release)
set -euo pipefail
cd "$(dirname "$0")"
PUBLICO="jotapefernandes/greenbeard-macos"
CHAVE_PRIVADA="$HOME/.ssh/greenbeard_release"
V="$(grep -m1 '^VERSAO' codigo/greenbeard.py | cut -d'"' -f2)"
[[ "$V" =~ ^[0-9]+(\.[0-9]+){0,2}$ ]] || { echo "versão inválida: $V"; exit 1; }
[ -f "$CHAVE_PRIVADA" ] || { echo "falta a chave $CHAVE_PRIVADA"; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "faça o commit antes de publicar"; exit 1; }
if gh release view "v$V" -R "$PUBLICO" >/dev/null 2>&1; then echo "v$V já foi publicada"; exit 1; fi

T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
gh repo clone "$PUBLICO" "$T/pub" -- -q
# copia tudo o que está no git, menos o histórico de versões
git ls-files -z | grep -zv '^versoes/' | while IFS= read -r -d '' f; do
  mkdir -p "$T/pub/$(dirname "$f")"; cp -p "$f" "$T/pub/$f"
done
# apaga do público o que saiu do privado
( cd "$T/pub" && git ls-files -z ) | while IFS= read -r -d '' f; do
  [ -e "$f" ] || git -C "$T/pub" rm -q -- "$f"
done
cd "$T/pub"
git add -A
git -c user.name="$(git -C "$OLDPWD" config user.name)" -c user.email="$(git -C "$OLDPWD" config user.email)" \
  commit -q -m "Greenbeard $V" || echo "(nada novo no código)"
git push -q origin HEAD

PKG="$T/greenbeard-$V.tar.gz"
git archive --prefix=greenbeard-macos/ -o "$PKG" HEAD
ssh-keygen -q -Y sign -f "$CHAVE_PRIVADA" -n file "$PKG"
grep -m1 '^CHAVE=' atualizar.sh | cut -d"'" -f2 > "$T/chave"
ssh-keygen -Y verify -f "$T/chave" -I greenbeard -n file -s "$PKG.sig" < "$PKG"
NOTAS="$(awk -F'|' -v v=" $V " '$2==v {gsub(/^ +| +$/,"",$3); print $3}' README.md)"
gh release create "v$V" -R "$PUBLICO" -t "Greenbeard $V" -n "${NOTAS:-Greenbeard $V}" "$PKG" "$PKG.sig"
echo "publicada: https://github.com/$PUBLICO/releases/tag/v$V"
