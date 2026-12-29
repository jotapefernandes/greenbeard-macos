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
# publica exatamente o último commit (o que não foi commitado fica de fora, mesmo que esteja na pasta)
[ -z "$(git status --porcelain)" ] || echo "aviso: há mudanças sem commit; elas NÃO vão para o público"
# --so-codigo: só atualiza o código do repositório público (ex.: README, licença), sem release nova
SO_CODIGO=0; [ "${1:-}" = "--so-codigo" ] && SO_CODIGO=1
if [ $SO_CODIGO = 0 ] && gh release view "v$V" -R "$PUBLICO" >/dev/null 2>&1; then echo "v$V já foi publicada"; exit 1; fi

T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
gh repo clone "$PUBLICO" "$T/pub" -- -q
# copia tudo o que está no git, menos o histórico de versões e a versão Windows (que tem repositório próprio)
mkdir "$T/commit"; git archive HEAD | tar -x -C "$T/commit"
git ls-files -z | grep -zvE '^(versoes/|windows/|publicar_windows\.sh$|\.github/workflows/windows\.yml$)' | while IFS= read -r -d '' f; do
  [ -e "$T/commit/$f" ] || continue
  mkdir -p "$T/pub/$(dirname "$f")"; cp -p "$T/commit/$f" "$T/pub/$f"
done
# apaga do público o que saiu do privado
( cd "$T/pub" && git ls-files -z ) | while IFS= read -r -d '' f; do
  [ -e "$T/commit/$f" ] || git -C "$T/pub" rm -q -- "$f"
done
cd "$T/pub"
git add -A
git -c user.name="$(git -C "$OLDPWD" config user.name)" -c user.email="$(git -C "$OLDPWD" config user.email)" \
  commit -q -m "Greenbeard $V" || echo "(nada novo no código)"
git push -q origin HEAD
if [ $SO_CODIGO = 1 ]; then echo "código atualizado em https://github.com/$PUBLICO"; exit 0; fi

PKG="$T/greenbeard-$V.tar.gz"
git archive --prefix=greenbeard-macos/ -o "$PKG" HEAD
ssh-keygen -q -Y sign -f "$CHAVE_PRIVADA" -n file "$PKG"
grep -m1 '^CHAVE=' atualizar.sh | cut -d"'" -f2 > "$T/chave"
ssh-keygen -Y verify -f "$T/chave" -I greenbeard -n file -s "$PKG.sig" < "$PKG"
NOTAS="$(awk -F'|' -v v=" $V " '$2==v {gsub(/^ +| +$/,"",$3); print $3}' README.md)"
# o atualizar.sh assinado também vai solto: é ele que o comando de instalação do README confere e roda
cp "$T/commit/atualizar.sh" "$T/atualizar.sh"
ssh-keygen -q -Y sign -f "$CHAVE_PRIVADA" -n file "$T/atualizar.sh"
ssh-keygen -Y verify -f "$T/chave" -I greenbeard -n file -s "$T/atualizar.sh.sig" < "$T/atualizar.sh"
gh release create "v$V" -R "$PUBLICO" -t "Greenbeard $V" -n "${NOTAS:-Greenbeard $V}" "$PKG" "$PKG.sig" \
  "$T/atualizar.sh" "$T/atualizar.sh.sig"
echo "publicada: https://github.com/$PUBLICO/releases/tag/v$V"
